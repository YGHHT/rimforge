"""Batch H: AI draft plan loop (docs/mcp-sort-transfer.md §5 acceptance 1-5, 11-14, 18)."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from rimforge.api import bridge as bridge_mod
from rimforge.core.errors import ErrorCode, RimForgeError
from rimforge.tools.registry import ToolScope

WRITE_SCOPES = frozenset({ToolScope.READ, ToolScope.WRITE})
READ_SCOPES = frozenset({ToolScope.READ})

TWO_MODS_CONFIG = (
    '<?xml version="1.0" encoding="utf-8"?><ModsConfigData><version>1.6</version>'
    "<activeMods><li>test.alpha</li><li>test.beta</li></activeMods></ModsConfigData>"
)


@pytest.fixture(autouse=True)
def _isolated_from_local_game(monkeypatch):
    """测试机可能装了 RimWorld:默认强制无游戏初始化."""
    real_detect = bridge_mod.detect_game_paths
    monkeypatch.setattr(
        bridge_mod,
        "detect_game_paths",
        lambda overrides=None: real_detect(overrides) if overrides else None,
    )


def _make_game(tmp_path: Path) -> Path:
    game = tmp_path / "steamapps" / "common" / "RimWorld"
    mods_dir = game / "Mods"
    mods_dir.mkdir(parents=True)
    for pid, name in (("test.alpha", "Alpha"), ("test.beta", "Beta")):
        mod = mods_dir / pid.replace(".", "_")
        (mod / "About").mkdir(parents=True)
        (mod / "About" / "About.xml").write_text(
            f"<ModData><name>{name}</name><packageId>{pid}</packageId>"
            "<author>x</author></ModData>",
            encoding="utf-8",
        )
    return game


def _bridge(tmp_path: Path):
    game = _make_game(tmp_path)
    config = tmp_path / "cfg" / "ModsConfig.xml"
    config.parent.mkdir(parents=True)
    config.write_text(TWO_MODS_CONFIG, encoding="utf-8")
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    assert bridge.apply_paths({"config_path": str(config), "game_dir": str(game)})["ok"]
    return bridge, config


def _write_registry(tmp_path: Path):
    """Standalone write-tool registry over a two-mod workspace (no game needed)."""
    from rimforge.core.models import Mod, ModSource
    from rimforge.services.load_order import LoadOrderStore
    from rimforge.services.snapshots import SnapshotService
    from rimforge.tools.registry import ToolRegistry
    from rimforge.tools.write import WriteContext, register_write_tools

    config = tmp_path / "ModsConfig.xml"
    config.write_text(TWO_MODS_CONFIG, encoding="utf-8")
    mods = {
        "test.alpha": Mod(package_id="test.alpha", name="Alpha", source=ModSource.LOCAL),
        "test.beta": Mod(package_id="test.beta", name="Beta", source=ModSource.LOCAL),
    }
    context = WriteContext(
        mods=mods,
        store=LoadOrderStore(config),
        snapshots=SnapshotService(tmp_path / "backups"),
    )
    registry = ToolRegistry()
    register_write_tools(registry, context)
    return registry, config, context


# ---- whitelist (§7.4 / acceptance 18) ----


def test_whitelist_names(tmp_path: Path) -> None:
    registry, _, _ = _write_registry(tmp_path)
    # §9.5 (2026-11):submit_alias_draft 加入白名单(同样只产草稿不落盘)
    assert registry.names() == ["list_snapshots", "submit_alias_draft", "submit_load_order"]
    for gone in ("apply_fix", "preview_fix", "rollback", "add_user_rules", "remove_user_rules", "sort_load_order"):
        assert gone not in registry.names()


def test_stdio_scopes_drop_write() -> None:
    from rimforge.cli import _stdio_scopes

    granted = _stdio_scopes(WRITE_SCOPES)
    assert granted == READ_SCOPES


def test_submit_without_write_scope_forbidden(tmp_path: Path) -> None:

    registry, _, _ = _write_registry(tmp_path)
    with pytest.raises(RimForgeError) as excinfo:
        registry.call("submit_load_order", {"order": ["test.alpha"]}, granted_scopes=READ_SCOPES)
    assert excinfo.value.code is ErrorCode.FORBIDDEN


# ---- submit: draft only, never writes (acceptance 1/2/4) ----


def test_submit_produces_draft_without_writing(tmp_path: Path) -> None:
    registry, config, _ = _write_registry(tmp_path)
    before_disk = config.read_text(encoding="utf-8")

    payload = registry.call(
        "submit_load_order",
        {"order": ["test.beta", "test.alpha"], "note": "beta first"},
        granted_scopes=WRITE_SCOPES,
    )

    assert config.read_text(encoding="utf-8") == before_disk  # R1: 不确认不落盘
    assert "accepted" not in payload and "snapshot_id" not in payload
    assert payload["plan_id"] and payload["base_fingerprint"]
    assert payload["before"] == ["test.alpha", "test.beta"]
    assert payload["after"] == ["test.beta", "test.alpha"]
    assert {"op": "move", "package_id": "test.beta", "from": 1, "to": 0} in payload["changes"]
    assert payload["issues"] == []  # 两模组无依赖,真实诊断无问题


def test_submit_unknown_ids_never_reject(tmp_path: Path) -> None:
    registry, _, context = _write_registry(tmp_path)
    payload = registry.call(
        "submit_load_order",
        {"order": ["test.beta", "test.alpha", "ghost.mod"]},
        granted_scopes=WRITE_SCOPES,
    )
    assert payload["unknown_ids"] == ["ghost.mod"]
    assert payload["after"] == ["test.beta", "test.alpha"]  # 未知项不进 after(§7.5)
    assert any("1 个未知模组" in w for w in payload["warnings"])
    assert not any(w == "ghost.mod" for w in payload["warnings"])  # 明细不逐条重复
    # 原始条目另存于计划(§7.1 unknown_from_input)
    plan = context.plan_store.pending()[0]
    assert plan.unknown_from_input == ["ghost.mod"]


def test_submit_rejects_empty_and_duplicates(tmp_path: Path) -> None:
    registry, _, _ = _write_registry(tmp_path)
    scopes = WRITE_SCOPES
    with pytest.raises(RimForgeError) as empty:
        registry.call("submit_load_order", {}, granted_scopes=scopes)
    assert empty.value.code is ErrorCode.INVALID_ARGUMENT
    with pytest.raises(RimForgeError) as dup:
        registry.call(
            "submit_load_order",
            {"order": ["test.alpha", "test.alpha"]},
            granted_scopes=scopes,
        )
    assert dup.value.code is ErrorCode.INVALID_ARGUMENT
    # 空数组也拒(实现注 ③:全禁用几乎必是失误)
    with pytest.raises(RimForgeError):
        registry.call("submit_load_order", {"order": []}, granted_scopes=scopes)


def test_submit_constraints_only_sorts(tmp_path: Path) -> None:
    registry, _, _ = _write_registry(tmp_path)
    payload = registry.call(
        "submit_load_order",
        {"constraints": [{"package_id": "test.alpha", "loadAfter": ["test.beta"]}]},
        granted_scopes=WRITE_SCOPES,
    )
    assert payload["after"] == ["test.beta", "test.alpha"]  # BMS:约束注入内置排序


def test_submit_order_wins_with_conflict_warning(tmp_path: Path) -> None:
    registry, _, _ = _write_registry(tmp_path)
    payload = registry.call(
        "submit_load_order",
        {
            "order": ["test.alpha", "test.beta"],
            "constraints": [{"package_id": "test.alpha", "loadAfter": ["test.beta"]}],
        },
        granted_scopes=WRITE_SCOPES,
    )
    assert payload["after"] == ["test.alpha", "test.beta"]  # order 优先
    assert any("约束冲突" in w for w in payload["warnings"])


# ---- PlanStore lifecycle (acceptance 11) ----


def test_plan_store_lifecycle_and_plan_not_found() -> None:
    from rimforge.core.plan import PlanStatus, PlanStore

    store = PlanStore()
    plan = store.create(source="mcp", before=["a", "b"], after=["b", "a"])
    assert plan.status is PlanStatus.PROPOSED
    assert plan.base_fingerprint

    store.mark_reviewed(plan.plan_id)
    assert store.get_pending(plan.plan_id).status is PlanStatus.REVIEWED

    consumed = store.consume(plan.plan_id)
    with pytest.raises(RimForgeError) as excinfo:
        store.consume(plan.plan_id)
    assert excinfo.value.code is ErrorCode.PLAN_NOT_FOUND

    store.complete(consumed, "snap123")
    assert store.pending() == []
    assert store.history()[0].status is PlanStatus.APPLIED
    assert store.history()[0].applied_snapshot_id == "snap123"


# ---- bridge confirm/reject (acceptance 3/12/13/17) ----


def test_confirm_applies_with_snapshot_and_audit(tmp_path: Path) -> None:
    bridge, config = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.beta", "test.alpha"])

    result = bridge.confirm_plan(plan.plan_id)

    assert result["ok"] and result["applied"] is True
    assert result["applied_order_len"] == 2
    assert result["snapshot_id"]
    assert "test.beta" in config.read_text(encoding="utf-8")
    assert bridge.plans.pending() == []
    assert bridge.plans.history()[0].status.value == "applied"
    # 第二次确认同一 plan → PLAN_NOT_FOUND(acceptance 11)
    again = bridge.confirm_plan(plan.plan_id)
    assert again["ok"] is False and again["error"]["code"] == "PLAN_NOT_FOUND"
    audit = bridge.mcp_get_audit(limit=10)
    assert any("confirm_plan" in item["tool"] for item in audit.get("items", []))


def test_confirm_stale_two_stage(tmp_path: Path) -> None:
    bridge, config = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.beta", "test.alpha"])
    # 用户手动保存了别的顺序(已保存改动)
    bridge.order_store.write(["test.beta", "test.alpha"])

    stale = bridge.confirm_plan(plan.plan_id)
    assert stale == {"ok": True, "stale": True, "manual_changes": 2}
    assert "test.alpha" in config.read_text(encoding="utf-8")  # 未应用

    applied = bridge.confirm_plan(plan.plan_id, confirm_overwrite=True)
    assert applied["applied"] is True


def test_confirm_unsaved_changes_counted(tmp_path: Path) -> None:
    """拖了没保存:UI 传 current_order,未保存改动必须计入 N(§7.6)."""
    bridge, _ = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.alpha", "test.beta"])

    stale = bridge.confirm_plan(plan.plan_id, current_order=["test.beta", "test.alpha"])
    assert stale["stale"] is True and stale["manual_changes"] == 2
    assert bridge.plans.pending()  # 未应用,草稿还在

    applied = bridge.confirm_plan(plan.plan_id, current_order=["test.beta", "test.alpha"], confirm_overwrite=True)
    assert applied["applied"] is True


def test_reject_plan(tmp_path: Path) -> None:
    bridge, _ = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.beta", "test.alpha"])

    assert bridge.reject_plan(plan.plan_id)["ok"] is True
    assert bridge.plans.pending() == []
    assert bridge.confirm_plan(plan.plan_id)["error"]["code"] == "PLAN_NOT_FOUND"
    audit = bridge.mcp_get_audit(limit=10)
    assert any("reject_plan" in item["tool"] for item in audit.get("items", []))


def test_get_plan_marks_reviewed(tmp_path: Path) -> None:
    bridge, _ = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.beta", "test.alpha"])

    detail = bridge.get_plan(plan.plan_id)
    assert detail["ok"] and detail["plan"]["note"] == ""
    assert bridge.plans.get_pending(plan.plan_id).status.value == "reviewed"


def test_adopt_plan_constraints(tmp_path: Path) -> None:
    bridge, _ = _bridge(tmp_path)
    plan = bridge.plans.create(
        source="mcp",
        before=["test.alpha", "test.beta"],
        after=["test.beta", "test.alpha"],
        constraints=[
            {"package_id": "test.alpha", "loadAfter": ["test.beta"]},
            {"package_id": "ghost.mod", "loadBefore": ["x.y"]},
        ],
    )

    result = bridge.adopt_plan_constraints(plan.plan_id)

    assert result["ok"] and result["applied"] == 2
    assert bridge.user_rules.all()["test.alpha"]["loadAfter"] == ["test.beta"]
    assert any("ghost.mod" in w for w in result["warnings"])


def test_concurrent_confirm_single_winner(tmp_path: Path) -> None:
    bridge, _config = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.beta", "test.alpha"])

    results: list[dict] = []
    barrier = threading.Barrier(2, timeout=5)

    def worker() -> None:
        barrier.wait()
        # 双方都已 ack 覆盖:跳过 stale 门,原子 consume 决出唯一赢家(§7.5 注 ④)
        results.append(bridge.confirm_plan(plan.plan_id, confirm_overwrite=True))

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    applied = [r for r in results if r.get("applied")]
    not_found = [r for r in results if r.get("error", {}).get("code") == "PLAN_NOT_FOUND"]
    assert len(applied) == 1 and len(not_found) == 1  # 实现注 ④:恰好一个赢家


# ---- snapshot ring retention (§7.1) ----


def test_snapshot_ring_keep_count(tmp_path: Path) -> None:
    from rimforge.services.snapshots import SnapshotService

    config = tmp_path / "ModsConfig.xml"
    config.write_text(TWO_MODS_CONFIG, encoding="utf-8")
    service = SnapshotService(tmp_path / "backups")
    for i in range(25):
        service.create(config, reason=f"ring{i}", source="test")
    assert len(service.list()) == 20  # 自动环形:最多 20 份

    removed = service.rotate(keep_days=30, keep_count=5)
    assert len(service.list()) == 5
    assert removed == 15


def test_undo_plan_apply_roundtrip(tmp_path: Path) -> None:
    """验收 17:应用成功后 ≤3 次点击回到确认前(toast 撤销 → undo_plan_apply)。"""
    bridge, config = _bridge(tmp_path)
    plan = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.beta", "test.alpha"])

    applied = bridge.confirm_plan(plan.plan_id)
    assert applied["applied"] is True
    applied_snapshot = applied["snapshot_id"]

    undo = bridge.undo_plan_apply(plan.plan_id)
    assert undo["ok"] is True
    assert undo["restored_snapshot_id"] == applied_snapshot  # 撤销恢复的是确认前快照
    assert undo["safety_snapshot_id"]  # 撤销本身也先拍了快照(可再撤销)
    assert bridge.plans.find(plan.plan_id).status.value == "rolled_back"
    assert "test.alpha" in config.read_text(encoding="utf-8")

    # 未应用的计划 → PLAN_NOT_FOUND(不假冒可撤销)
    fresh = bridge.plans.create(source="mcp", before=["test.alpha", "test.beta"], after=["test.alpha", "test.beta"])
    missing = bridge.undo_plan_apply(fresh.plan_id)
    assert missing["ok"] is False and missing["error"]["code"] == "PLAN_NOT_FOUND"

    # 审计串链:mcp 提交 → ui 确认 → ui 撤销(§7.6)
    audit = bridge.mcp_get_audit(limit=10)
    tools = [item["tool"] for item in audit.get("items", [])]
    assert any("confirm_plan" in tool for tool in tools)
    assert any("undo_plan_apply" in tool for tool in tools)


def test_sorter_tier_zero_and_strategies() -> None:
    """I 批:tier zero 恒最前;classic/edge-enhanced 接受并输出合法序。"""
    from rimforge.core.models import EffectiveRules, Mod, ModSource
    from rimforge.core.sorter import sort_mods

    mods = {
        pid: Mod(package_id=pid, name=pid, source=ModSource.LOCAL)
        for pid in ("brrainz.harmony", "ludeon.rimworld", "test.content", "test.patcher")
    }
    rules = {pid: EffectiveRules(package_id=pid) for pid in mods}
    for strategy in ("weighted-topological", "classic", "edge-enhanced"):
        result = sort_mods(mods, rules, strategy=strategy)
        assert set(result.sorted_ids[:2]) == {"brrainz.harmony", "ludeon.rimworld"}
        assert result.sorted_ids[-1] in ("test.content", "test.patcher")

    # tier_zero_extra 设置附加清单生效:patcher 进 tier0 段(组内按基础权重排位)
    result = sort_mods(mods, rules, tier_zero_extra=["test.patcher"])
    assert set(result.sorted_ids[:3]) == {"brrainz.harmony", "ludeon.rimworld", "test.patcher"}
    assert result.sorted_ids[-1] == "test.content"

    # 破环解释带环路径(MO2/RimCrow 可解释语义)
    from rimforge.core.models import ModRule, RuleSource, RuleType

    rules["test.content"] = EffectiveRules(
        package_id="test.content",
        rules=[ModRule(target_id="test.patcher", rule_type=RuleType.LOAD_AFTER, source=RuleSource.USER)],
    )
    rules["test.patcher"] = EffectiveRules(
        package_id="test.patcher",
        rules=[ModRule(target_id="test.content", rule_type=RuleType.LOAD_AFTER, source=RuleSource.USER)],
    )
    broken = sort_mods(mods, rules)
    assert broken.warnings, "cycle should be broken and reported"
    assert "->" in broken.warnings[0].to_issue().evidence


def test_user_rule_meta_and_origin(tmp_path: Path) -> None:
    """J 批:origin/reason 可追溯;采纳写 ai_draft;remove 清 meta;comment 编辑保留 origin。"""
    from rimforge.services.user_rules import UserRulesStore

    store = UserRulesStore(tmp_path / "user_rules.json")
    store.add("a.b", "incompatibleWith", "c.d")
    store.set_meta("a.b", "incompatibleWith", "c.d", {"origin": "ai_draft", "reason": "CE 冲突"})
    assert store.get_meta("a.b", "incompatibleWith", "c.d")["origin"] == "ai_draft"

    # 编辑器一期:改 comment 不动 origin/reason
    existing = store.get_meta("a.b", "incompatibleWith", "c.d")
    store.set_meta("a.b", "incompatibleWith", "c.d", {**existing, "comment": "CE 用户备注"})
    meta = store.get_meta("a.b", "incompatibleWith", "c.d")
    assert meta["origin"] == "ai_draft" and meta["comment"] == "CE 用户备注" and meta["reason"] == "CE 冲突"

    store.remove("a.b", "incompatibleWith", "c.d")
    assert store.get_meta("a.b", "incompatibleWith", "c.d") == {}


def test_external_db_source_modes(tmp_path: Path) -> None:
    """J 批:四来源模式;应用≠更新;none=库视为不存在但本地数据保留。"""
    from rimforge.core.errors import RimForgeError
    from rimforge.services.external_dbs import ExternalDbManager

    root = tmp_path
    mgr = ExternalDbManager(root)
    mgr.configure("use_this_instead", "github", repo="RimSort/Use-This-Instead-Database")
    info = mgr.apply_source("use_this_instead")
    assert info["mode"] == "github" and "archive/refs/heads" in info["url"]

    # 应用≠更新:configure 只写配置;none 模式下 update 拒绝(库视为不存在)
    mgr.configure("use_this_instead", "none")
    with pytest.raises(RimForgeError):
        mgr.get("use_this_instead").update()

    # 配置持久化 + 本地数据保留语义(数据文件不被清除)
    assert mgr.sources()[0]["name"] == "workshop_db"
    reloaded = ExternalDbManager(root)
    assert reloaded.apply_source("use_this_instead")["mode"] == "none"


def test_create_fix_plan_transitive_enable(tmp_path: Path) -> None:
    """J 批:create_fix_plan 传递依赖闭包 → enable;kind=fix;复用两段式。"""
    game = tmp_path / "steamapps" / "common" / "RimWorld"
    mods_dir = game / "Mods"
    mods_dir.mkdir(parents=True)
    for pid, name in (("test.alpha", "Alpha"), ("test.lib", "Lib")):
        mod = mods_dir / pid.replace(".", "_")
        (mod / "About").mkdir(parents=True)
        deps = "<li>test.lib</li>" if pid == "test.alpha" else ""
        (mod / "About" / "About.xml").write_text(
            f"<ModData><name>{name}</name><packageId>{pid}</packageId>{deps and f'<modDependencies>{deps}</modDependencies>'}<author>x</author></ModData>",
            encoding="utf-8",
        )
    config = tmp_path / "cfg" / "ModsConfig.xml"
    config.parent.mkdir(parents=True)
    # 场景:两模组都装了但都没启用(fix 的典型场景)
    config.write_text(
        '<?xml version="1.0" encoding="utf-8"?><ModsConfigData><version>1.6</version>'
        "<activeMods></activeMods></ModsConfigData>",
        encoding="utf-8",
    )
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    assert bridge.apply_paths({"config_path": str(config), "game_dir": str(game)})["ok"]

    res = bridge.create_fix_plan("test.alpha")
    assert res["ok"] is True
    assert set(res["to_enable"]) == {"test.alpha", "test.lib"}  # 传递闭包
    assert res["plan"]["kind"] == "fix"

    applied = bridge.confirm_plan(res["plan"]["plan_id"])
    assert applied["applied"] is True
    assert set(bridge.active_ids) == {"test.alpha", "test.lib"}


def test_mod_alternatives(tmp_path: Path) -> None:
    """K 批:use_this_instead 命中 → 独立小卡数据;未加载/无命中 = 空(诚实)。"""
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    # 没装库 → 空
    assert bridge._mod_alternatives("test.anything") == []
    # 手工放一个库文件 → 多候选拿到 name/workshop_id
    db_dir = tmp_path / "data" / "dbs" / "use_this_instead"
    db_dir.mkdir(parents=True)
    (db_dir / "data.json").write_text(
        '{"test.oldmod": {"suggestions": [{"name": "New Mod", "steamId": "12345"}]}}',
        encoding="utf-8",
    )
    items = bridge._mod_alternatives("test.oldmod")
    assert items == [{"name": "New Mod", "workshop_id": "12345", "url": ""}]

"""AI 别名草稿(MCP 白名单 §9.5) + 翻译语言包(RimCrow language_pack_ownership 语义)单测。"""

from __future__ import annotations

from pathlib import Path

import pytest

from rimforge.core.errors import ErrorCode, RimForgeError
from rimforge.services.alias_drafts import AliasDraftItem, AliasDraftStore
from rimforge.services.language_packs import (
    inspect_language_pack_dir,
    normalize_language_code,
    resolve_ownership,
    tighten_language_packs,
)
from rimforge.tools.registry import ToolScope

READ_SCOPES = frozenset({ToolScope.READ})
WRITE_SCOPES = frozenset({ToolScope.READ, ToolScope.WRITE})

TWO_MODS_CONFIG = (
    '<?xml version="1.0" encoding="utf-8"?><ModsConfigData><version>1.6</version>'
    "<activeMods><li>test.alpha</li><li>test.beta</li></activeMods></ModsConfigData>"
)


@pytest.fixture(autouse=True)
def _isolated_from_local_game(monkeypatch):
    """测试机可能装了 RimWorld:默认强制无游戏初始化."""
    from rimforge.api import bridge as bridge_mod

    real_detect = bridge_mod.detect_game_paths
    monkeypatch.setattr(
        bridge_mod,
        "detect_game_paths",
        lambda overrides=None: real_detect(overrides) if overrides else None,
    )


# ---- 语言码归一 ----


def test_normalize_language_code() -> None:
    assert normalize_language_code("Chinese (Simplified)") == "zh-CN"
    assert normalize_language_code("简体中文") == "zh-CN"
    assert normalize_language_code("SCHINESE") == "zh-CN"
    assert normalize_language_code("English") == "en"
    assert normalize_language_code("Klingon") == "Klingon"
    assert normalize_language_code("") == ""


# ---- 识别:纯 Languages 内容 = 语言包 ----


def _make_mod(root: Path, *, languages: bool = False, dll: bool = False, textures: bool = False) -> Path:
    mod = root
    mod.mkdir(parents=True)
    if languages:
        lang = mod / "Languages" / "zh-CN"
        lang.mkdir(parents=True)
        (lang / "DefInjected" / "ThingDef.xml").parent.mkdir(parents=True)
        (lang / "DefInjected" / "ThingDef.xml").write_text("<LanguageData></LanguageData>", encoding="utf-8")
    if dll:
        asm = mod / "Assemblies"
        asm.mkdir()
        (asm / "Mod.dll").write_bytes(b"MZ")
    if textures:
        tex = mod / "Textures"
        tex.mkdir()
        (tex / "icon.png").write_bytes(b"PNG")
    return mod


def test_inspect_language_pack_dir_detects_pure_translation(tmp_path: Path) -> None:
    pack = _make_mod(tmp_path / "pack", languages=True)
    assert inspect_language_pack_dir(pack) == ["zh-CN"]


def test_inspect_language_pack_dir_rejects_dll_and_textures(tmp_path: Path) -> None:
    with_dll = _make_mod(tmp_path / "with_dll", languages=True, dll=True)
    with_tex = _make_mod(tmp_path / "with_tex", languages=True, textures=True)
    plain = _make_mod(tmp_path / "plain")
    empty_langs = tmp_path / "empty"
    (empty_langs / "Languages").mkdir(parents=True)
    assert inspect_language_pack_dir(with_dll) is None
    assert inspect_language_pack_dir(with_tex) is None
    assert inspect_language_pack_dir(plain) is None
    assert inspect_language_pack_dir(empty_langs) is None


# ---- 归属判定:RimCrow 置信度矩阵 ----


def _index(*mods: dict) -> dict[str, dict]:
    return {mod["package_id"]: mod for mod in mods}


def test_resolve_ownership_single_dependency_high() -> None:
    pack = {"package_id": "pack.zh", "dependencies": ["target.mod"], "load_after": []}
    index = _index(
        pack,
        {"package_id": "target.mod", "name": "Target"},
    )
    result = resolve_ownership(pack, index, {"pack.zh"})
    assert result["summary_confidence"] == "high"
    assert [owner["package_id"] for owner in result["owners"]] == ["target.mod"]


def test_resolve_ownership_single_load_after_medium() -> None:
    pack = {"package_id": "pack.zh", "dependencies": [], "load_after": ["target.mod"]}
    index = _index(pack, {"package_id": "target.mod", "name": "Target"})
    result = resolve_ownership(pack, index, {"pack.zh"})
    assert result["summary_confidence"] == "medium"
    assert result["relation_type"] == "single"


def test_resolve_ownership_filters_hard_noise_and_lang_packs() -> None:
    pack = {
        "package_id": "pack.zh",
        "dependencies": ["ludeon.rimworld", "brrainz.harmony", "other.pack", "target.mod"],
        "load_after": [],
    }
    index = _index(pack, {"package_id": "other.pack"}, {"package_id": "target.mod"})
    result = resolve_ownership(pack, index, {"pack.zh", "other.pack"})
    assert [owner["package_id"] for owner in result["owners"]] == ["target.mod"]


def test_resolve_ownership_not_installed_low() -> None:
    pack = {"package_id": "pack.zh", "dependencies": ["missing.mod"], "load_after": []}
    index = _index(pack)
    result = resolve_ownership(pack, index, {"pack.zh"})
    assert result["summary_confidence"] == "low"
    assert result["owners"][0]["is_installed"] is False


def test_resolve_ownership_user_override_replace_and_merge() -> None:
    pack = {"package_id": "pack.zh", "dependencies": ["dep.mod"], "load_after": ["after.mod"]}
    index = _index(pack, {"package_id": "dep.mod"}, {"package_id": "after.mod"}, {"package_id": "manual.mod"})
    replaced = resolve_ownership(pack, index, {"pack.zh"}, {"owners": ["manual.mod"], "replace": True})
    assert [owner["package_id"] for owner in replaced["owners"]] == ["manual.mod"]
    assert replaced["summary_confidence"] == "high"
    assert replaced["source"] == "user"

    merged = resolve_ownership(pack, index, {"pack.zh"}, {"owners": ["manual.mod"], "replace": False})
    owner_ids = {owner["package_id"] for owner in merged["owners"]}
    assert owner_ids == {"manual.mod", "dep.mod"}  # 分析结果单一 dependency 保留 + 覆盖并入
    assert merged["source"] == "mixed"


# ---- 贴边:RimCrow language_packs_follow_targets 语义 ----


def test_tighten_moves_pack_behind_last_owner() -> None:
    pack = {"package_id": "pack.zh", "load_before": []}
    mods_index = _index(
        {"package_id": "a"},
        {"package_id": "b"},
        pack,
        {"package_id": "c"},
    )
    ownership = {
        "pack.zh": {
            "summary_confidence": "high",
            "owners": [{"package_id": "a"}, {"package_id": "b"}],
        }
    }
    order, moved = tighten_language_packs(["a", "b", "pack.zh", "c"], ownership, mods_index)
    assert order == ["a", "b", "pack.zh", "c"]  # 已在最后归属之后 → 不动
    assert moved == []


def test_tighten_moves_earlier_and_respects_safety() -> None:
    pack = {"package_id": "pack.zh", "load_before": []}
    other = {"package_id": "other", "dependencies": ["pack.zh"]}
    mods_index = _index(pack, other, {"package_id": "a"}, {"package_id": "b"})
    ownership = {
        "pack.zh": {"summary_confidence": "high", "owners": [{"package_id": "a"}]},
    }
    # other 依赖 pack 且位于 a 与 pack 之间 → 移动会破坏依赖,放弃
    order, moved = tighten_language_packs(["a", "other", "pack.zh", "b"], ownership, mods_index)
    assert order == ["a", "other", "pack.zh", "b"]
    assert moved == []

    # 无阻碍 → 移到归属 a 之后
    order, moved = tighten_language_packs(["a", "b", "pack.zh"], ownership, mods_index)
    assert order == ["a", "pack.zh", "b"]
    assert moved and moved[0]["package_id"] == "pack.zh"


def test_tighten_skips_low_confidence() -> None:
    pack = {"package_id": "pack.zh", "load_before": []}
    mods_index = _index(pack, {"package_id": "a"})
    ownership = {"pack.zh": {"summary_confidence": "low", "owners": [{"package_id": "a"}]}}
    order, moved = tighten_language_packs(["a", "pack.zh"], ownership, mods_index)
    assert moved == [] and order == ["a", "pack.zh"]


# ---- 别名草稿存储 ----


def test_alias_draft_store_lifecycle() -> None:
    store = AliasDraftStore()
    draft = store.create(items=[AliasDraftItem(package_id="a", alias="甲")], unknown_ids=["zz"])
    assert store.pending()[0].draft_id == draft.draft_id
    consumed = store.consume(draft.draft_id)
    store.mark_applied(consumed)
    assert store.pending() == []
    assert store.history()[0].status.value == "applied"
    with pytest.raises(RimForgeError) as excinfo:
        store.consume(draft.draft_id)
    assert excinfo.value.code is ErrorCode.PLAN_NOT_FOUND


# ---- submit_alias_draft 工具(白名单 §9.5) ----


def _write_registry(tmp_path: Path):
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
    return registry, context


def test_submit_alias_draft_creates_pending_draft(tmp_path: Path) -> None:
    registry, context = _write_registry(tmp_path)
    result = registry.call(
        "submit_alias_draft",
        {
            "items": [
                {"package_id": "test.alpha", "alias": "阿尔法", "note": "新手提示"},
                {"package_id": "ghost.mod", "alias": "幽灵"},
                {"package_id": "test.beta", "alias": "", "note": ""},
            ]
        },
        granted_scopes=WRITE_SCOPES,
    )
    assert result["item_count"] == 2  # 未知项不进 items
    assert result["unknown_ids"] == ["ghost.mod"]
    draft = context.alias_drafts.pending()[0]
    assert [item.package_id for item in draft.items] == ["test.alpha", "test.beta"]
    assert draft.items[1].alias == ""  # 空值保留,审阅可见


def test_submit_alias_draft_requires_write_scope_and_items(tmp_path: Path) -> None:
    registry, _ = _write_registry(tmp_path)
    with pytest.raises(RimForgeError) as excinfo:
        registry.call("submit_alias_draft", {"items": [{"package_id": "test.alpha"}]}, granted_scopes=READ_SCOPES)
    assert excinfo.value.code is ErrorCode.FORBIDDEN
    with pytest.raises(RimForgeError) as empty:
        registry.call("submit_alias_draft", {"items": []}, granted_scopes=WRITE_SCOPES)
    assert empty.value.code is ErrorCode.INVALID_ARGUMENT


def test_alias_draft_apply_skips_empty_and_unknown(tmp_path: Path) -> None:
    from rimforge.api import bridge as bridge_mod

    game_root = tmp_path / "game"
    game = game_root / "Mods"
    game.mkdir(parents=True)
    for pid, name in (("test.alpha", "Alpha"), ("test.beta", "Beta")):
        mod = game / pid.replace(".", "_")
        (mod / "About").mkdir(parents=True)
        (mod / "About" / "About.xml").write_text(
            f"<ModData><name>{name}</name><packageId>{pid}</packageId></ModData>",
            encoding="utf-8",
        )
    config = tmp_path / "cfg" / "ModsConfig.xml"
    config.parent.mkdir(parents=True)
    config.write_text(TWO_MODS_CONFIG, encoding="utf-8")
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    assert bridge.apply_paths({"config_path": str(config), "game_dir": str(game_root)})["ok"]
    bridge.rescan()  # 同步扫描,填充 domain_mods

    registry = bridge.build_live_registry()
    registry.call(
        "submit_alias_draft",
        {
            "items": [
                {"package_id": "test.alpha", "alias": "阿尔法", "note": ""},
                {"package_id": "test.beta", "alias": "", "note": "备注-only"},
            ]
        },
        granted_scopes=WRITE_SCOPES,
    )
    draft = bridge.alias_drafts.pending()[0]

    # UI 编辑后应用:alpha 的备注被清空(不写回),beta 只写备注
    result = bridge.alias_draft_apply(
        draft.draft_id,
        items=[
            {"package_id": "test.alpha", "alias": "阿尔法", "note": ""},
            {"package_id": "test.beta", "alias": "", "note": "备注-only"},
        ],
    )
    assert result["ok"] and result["applied"] == 2
    user_data = bridge.user_data.all()
    assert user_data["test.alpha"]["alias"] == "阿尔法"
    assert user_data["test.alpha"].get("note", "") == ""
    assert user_data["test.beta"]["note"] == "备注-only"
    assert bridge.alias_drafts.pending() == []
    assert bridge.alias_drafts.history()[0].status.value == "applied"

    # 已应用的草稿再次应用 → PLAN_NOT_FOUND
    with pytest.raises(RimForgeError) as excinfo:
        bridge.alias_draft_apply(draft.draft_id)
    assert excinfo.value.code is ErrorCode.PLAN_NOT_FOUND

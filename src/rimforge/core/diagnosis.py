"""Load-order diagnostics: violations, missing deps, incompatibilities, duplicates."""

from __future__ import annotations

import logging
import re

from .models import EffectiveRules, Issue, IssueSeverity, Mod, RuleType

logger = logging.getLogger(__name__)


def _issue(
    issue_id: str,
    severity: IssueSeverity,
    issue_type: str,
    mods: list[str],
    message: str,
    evidence: str = "",
    suggested_actions: list[str] | None = None,
    soft: bool = False,
) -> Issue:
    return Issue(
        id=issue_id,
        severity=severity,
        type=issue_type,
        mods=mods,
        message=message,
        evidence=evidence,
        suggested_actions=suggested_actions or [],
        soft=soft,
    )


def _label(mods: dict[str, Mod], package_id: str) -> str:
    """Human label for a package id: display name when known, id otherwise."""
    mod = mods.get(package_id.lower())
    if mod is not None and mod.name:
        return mod.name
    return package_id


def _dependency_label(mod: Mod, package_id: str, mods: dict[str, Mod]) -> str:
    """Prefer the name the dependent mod declared, then the scanned mod name."""
    declared = (mod.dependency_details or {}).get(package_id.lower(), {})
    declared_name = declared.get("name", "").strip()
    if declared_name:
        return declared_name
    return _label(mods, package_id)


def check_rule_violations(
    ordered_ids: list[str],
    rules: dict[str, EffectiveRules],
    mods: dict[str, Mod] | None = None,
) -> list[Issue]:
    """Report ordering rules violated by the current order."""
    labels = mods or {}
    positions = {package_id: index for index, package_id in enumerate(ordered_ids)}
    issues: list[Issue] = []
    for package_id, effective in rules.items():
        own = positions.get(package_id)
        if own is None:
            continue
        for rule in effective.rules:
            target = rule.target_id.lower()
            other = positions.get(target)
            if other is None:
                continue
            if rule.rule_type in (RuleType.LOAD_AFTER, RuleType.FORCE_AFTER) and own <= other:
                issues.append(
                    _issue(
                        f"violation:{package_id}:{target}:after",
                        IssueSeverity.WARNING,
                        "load_after_violated",
                        [package_id, target],
                        f"「{_label(labels, package_id)}」应排在「{_label(labels, target)}」之后",
                        f"positions {own} vs {other}",
                        suggested_actions=["使用自动排序，或把该模组拖到目标模组下方"],
                    )
                )
            elif rule.rule_type in (RuleType.LOAD_BEFORE, RuleType.FORCE_BEFORE) and own >= other:
                issues.append(
                    _issue(
                        f"violation:{package_id}:{target}:before",
                        IssueSeverity.WARNING,
                        "load_before_violated",
                        [package_id, target],
                        f"「{_label(labels, package_id)}」应排在「{_label(labels, target)}」之前",
                        f"positions {own} vs {other}",
                        suggested_actions=["使用自动排序，或把该模组拖到目标模组上方"],
                    )
                )
    return issues


def check_missing_dependencies(
    active_ids: list[str],
    mods: dict[str, Mod],
) -> list[Issue]:
    """Report active mods whose dependencies are not active."""
    active = {package_id.lower() for package_id in active_ids}
    issues: list[Issue] = []
    for package_id in active:
        mod = mods.get(package_id)
        if mod is None:
            continue
        missing = [dep.lower() for dep in mod.dependencies if dep.lower() not in active]
        if missing:
            entries = [(dep, _dependency_label(mod, dep, mods)) for dep in missing]
            names = [name for _, name in entries]
            host = mod.name or package_id
            actions = [
                f"{'启用' if dep in mods else '安装并启用'}前置模组「{name}」"
                for dep, name in entries
            ]
            issues.append(
                _issue(
                    f"missing-dep:{package_id}",
                    IssueSeverity.ERROR,
                    "missing_dependency",
                    [package_id, *missing],
                    f"「{host}」缺少前置模组：{'、'.join(f'「{name}」' for name in names)}",
                    "、".join(missing),
                    suggested_actions=actions,
                )
            )
    return issues


def check_incompatibilities(
    active_ids: list[str],
    rules: dict[str, EffectiveRules],
    mods: dict[str, Mod] | None = None,
) -> list[Issue]:
    """Report mutually incompatible active mods."""
    labels = mods or {}
    active = {package_id.lower() for package_id in active_ids}
    seen: set[tuple[str, ...]] = set()
    issues: list[Issue] = []
    for package_id, effective in rules.items():
        if package_id not in active:
            continue
        for rule in effective.rules:
            target = rule.target_id.lower()
            if rule.rule_type is RuleType.INCOMPATIBLE and target in active:
                pair = tuple(sorted((package_id, target)))
                if pair in seen:
                    continue
                seen.add(pair)
                issues.append(
                    _issue(
                        f"incompatible:{pair[0]}:{pair[1]}",
                        IssueSeverity.ERROR,
                        "incompatible",
                        [pair[0], pair[1]],
                        f"「{_label(labels, pair[0])}」与「{_label(labels, pair[1])}」声明不兼容",
                        suggested_actions=[f"停用「{_label(labels, pair[1])}」或寻找兼容补丁"],
                    )
                )
    return issues


def check_duplicate_package_ids(mods: dict[str, Mod]) -> list[Issue]:
    """Report package ids that exist in more than one source location."""
    by_id: dict[str, list[str]] = {}
    for package_id, mod in mods.items():
        by_id.setdefault(package_id, []).append(str(mod.path or package_id))
    return [
        _issue(
            f"duplicate:{package_id}",
            IssueSeverity.WARNING,
            "duplicate_package_id",
            [package_id],
            f"{_label(mods, package_id)} 存在多个副本",
            ", ".join(paths),
        )
        for package_id, paths in sorted(by_id.items())
        if len(paths) > 1
    ]


def _major_minor(version: str) -> tuple[int, int] | None:
    match = re.match(r"^v?(\d+)\.(\d+)", version.strip())
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def check_version_support(
    active_ids: list[str],
    mods: dict[str, Mod],
    game_version: str = "",
    ignore_ids: frozenset[str] | set[str] = frozenset(),
) -> list[Issue]:
    """Report active mods whose supportedVersions excludes the running game
    version (RimSort 版本不匹配语义,行为参考,未复制源码);ignore_ids =
    无版本警告库(ModIdsToFix 语义)命中的包,不再报。"""
    game_mm = _major_minor(game_version)
    if game_mm is None:
        return []
    # Waylith(1.7+)官方对 1.6 模组有向后兼容:声明过 ≥1.6 的不匹配算软警告
    # (RimSort #2615 语义——仍是 warning,前端按低强度渲染)
    waylith = game_mm >= (1, 7)
    seen: set[str] = set()
    unsupported: list[tuple[str, str, str, bool]] = []  # (packageId, 显示名, 声明版本串, soft)
    for package_id in active_ids:
        mod = mods.get(package_id.lower())
        if mod is None or not mod.supported_versions:
            continue
        if package_id.lower() in ignore_ids or package_id in ignore_ids:
            continue
        supported = {
            mm
            for entry in mod.supported_versions
            if (mm := _major_minor(entry)) is not None
        }
        if game_mm in supported:
            continue
        if package_id in seen:
            continue
        seen.add(package_id)
        claimed = "/".join(dict.fromkeys(mod.supported_versions))
        soft = waylith and any(mm >= (1, 6) for mm in supported)
        unsupported.append((package_id, _label(mods, package_id), claimed, soft))
    if not unsupported:
        return []
    soft_count = sum(1 for *_, soft in unsupported if soft)
    logger.debug("版本警告 %d 条,其中软警告 %d 条(游戏版本 %s)", len(unsupported), soft_count, game_version)
    _SOFT_HINT = "（软警告：Waylith 1.7 向后兼容 1.6 模组）"
    if len(unsupported) == 1:
        package_id, label, claimed, soft = unsupported[0]
        return [
            _issue(
                f"version:{package_id.lower()}",
                IssueSeverity.WARNING,
                "version_unsupported",
                [package_id],
                f"「{label}」声明的支持版本为 {claimed}，不包含当前游戏版本 {game_version}{_SOFT_HINT if soft else ''}",
                suggested_actions=["检查该模组是否有适配新版本的更新", "确认游戏版本与模组声明版本是否匹配"],
                soft=soft,
            )
        ]
    # 同一条模板的版本警告并成一张卡:问题清单不再被十几条"声明版本为…"刷屏,
    # 每个模组仍在 mods 清单里,可逐个点击定位;全部软警告时整卡降级展示
    all_soft = soft_count == len(unsupported)
    return [
        _issue(
            "version-unsupported",
            IssueSeverity.WARNING,
            "version_unsupported",
            [pid for pid, _, _, _ in unsupported],
            f"{len(unsupported)} 个模组声明的支持版本不包含当前游戏版本 {game_version}{_SOFT_HINT if all_soft else ''}",
            evidence="\n".join(f"{label}: {claimed}" for _, label, claimed, _ in unsupported),
            suggested_actions=["检查这些模组是否有适配新版本的更新", "确认游戏版本与模组声明版本是否匹配"],
            soft=all_soft,
        )
    ]


def diagnose_load_order(
    ordered_ids: list[str],
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
    game_version: str = "",
    version_ignore_ids: frozenset[str] | set[str] = frozenset(),
) -> list[Issue]:
    """Run every diagnostic and merge results, deduplicated and sorted."""
    logger.debug(
        "诊断:清单 %d 项,规则 %d 个来源,游戏版本 %s,免版本警告 %d 个",
        len(ordered_ids), len(rules), game_version or "未知", len(version_ignore_ids),
    )
    issues: list[Issue] = []
    issues.extend(check_rule_violations(ordered_ids, rules, mods))
    issues.extend(check_missing_dependencies(ordered_ids, mods))
    issues.extend(check_incompatibilities(ordered_ids, rules, mods))
    issues.extend(check_duplicate_package_ids(mods))
    issues.extend(check_version_support(ordered_ids, mods, game_version, version_ignore_ids))
    unique: dict[str, Issue] = {issue.id: issue for issue in issues}
    severity_rank = {IssueSeverity.ERROR: 0, IssueSeverity.WARNING: 1, IssueSeverity.INFO: 2}
    # 明细逐条落 DEBUG:幻影错误(清单来源不对)靠这条对现场
    merged = sorted(unique.values(), key=lambda issue: (severity_rank[issue.severity], issue.id))
    for issue in merged:
        logger.debug("诊断:%s[%s] %s", issue.type, issue.severity.value, issue.id)
    return merged

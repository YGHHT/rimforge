"""Load-order diagnostics: violations, missing deps, incompatibilities, duplicates."""

from __future__ import annotations

import re

from .models import EffectiveRules, Issue, IssueSeverity, Mod, RuleType


def _issue(
    issue_id: str,
    severity: IssueSeverity,
    issue_type: str,
    mods: list[str],
    message: str,
    evidence: str = "",
    suggested_actions: list[str] | None = None,
) -> Issue:
    return Issue(
        id=issue_id,
        severity=severity,
        type=issue_type,
        mods=mods,
        message=message,
        evidence=evidence,
        suggested_actions=suggested_actions or [],
    )


def check_rule_violations(
    ordered_ids: list[str],
    rules: dict[str, EffectiveRules],
) -> list[Issue]:
    """Report ordering rules violated by the current order."""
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
                        f"{package_id} should load after {target}",
                        f"positions {own} vs {other}",
                    )
                )
            elif rule.rule_type in (RuleType.LOAD_BEFORE, RuleType.FORCE_BEFORE) and own >= other:
                issues.append(
                    _issue(
                        f"violation:{package_id}:{target}:before",
                        IssueSeverity.WARNING,
                        "load_before_violated",
                        [package_id, target],
                        f"{package_id} should load before {target}",
                        f"positions {own} vs {other}",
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
            issues.append(
                _issue(
                    f"missing-dep:{package_id}",
                    IssueSeverity.ERROR,
                    "missing_dependency",
                    [package_id, *missing],
                    f"{package_id} is missing dependencies: {', '.join(missing)}",
                    suggested_actions=[f"启用缺失依赖 {dep}" for dep in missing],
                )
            )
    return issues


def check_incompatibilities(
    active_ids: list[str],
    rules: dict[str, EffectiveRules],
) -> list[Issue]:
    """Report mutually incompatible active mods."""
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
                        f"{pair[0]} is incompatible with {pair[1]}",
                        suggested_actions=[f"停用 {pair[1]} 或寻找兼容补丁"],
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
            f"{package_id} exists in multiple locations",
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
    issues: list[Issue] = []
    seen: set[str] = set()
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
        issues.append(
            _issue(
                f"version:{package_id.lower()}",
                IssueSeverity.WARNING,
                "version_unsupported",
                [package_id],
                f"{package_id} declares support for {claimed}, which does not include game version {game_version}",
                suggested_actions=["检查该模组是否有适配新版本的更新", "确认游戏版本与模组声明版本是否匹配"],
            )
        )
    return issues


def diagnose_load_order(
    ordered_ids: list[str],
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
    game_version: str = "",
    version_ignore_ids: frozenset[str] | set[str] = frozenset(),
) -> list[Issue]:
    """Run every diagnostic and merge results, deduplicated and sorted."""
    issues: list[Issue] = []
    issues.extend(check_rule_violations(ordered_ids, rules))
    issues.extend(check_missing_dependencies(ordered_ids, mods))
    issues.extend(check_incompatibilities(ordered_ids, rules))
    issues.extend(check_duplicate_package_ids(mods))
    issues.extend(check_version_support(ordered_ids, mods, game_version, version_ignore_ids))
    unique: dict[str, Issue] = {issue.id: issue for issue in issues}
    severity_rank = {IssueSeverity.ERROR: 0, IssueSeverity.WARNING: 1, IssueSeverity.INFO: 2}
    return sorted(unique.values(), key=lambda issue: (severity_rank[issue.severity], issue.id))

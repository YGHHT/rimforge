"""Load-order diagnostics: violations, missing deps, incompatibilities, duplicates."""

from __future__ import annotations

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
                    suggested_actions=[
                        {"type": "enable_mod", "package_id": dep} for dep in missing
                    ],
                )
            )
    return issues


def check_incompatibilities(
    active_ids: list[str],
    rules: dict[str, EffectiveRules],
) -> list[Issue]:
    """Report mutually incompatible active mods."""
    active = {package_id.lower() for package_id in active_ids}
    seen: set[tuple[str, str]] = set()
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
                        suggested_actions=[{"type": "disable_mod", "package_id": pair[1]}],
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


def diagnose_load_order(
    ordered_ids: list[str],
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
) -> list[Issue]:
    """Run every diagnostic and merge results, deduplicated and sorted."""
    issues: list[Issue] = []
    issues.extend(check_rule_violations(ordered_ids, rules))
    issues.extend(check_missing_dependencies(ordered_ids, mods))
    issues.extend(check_incompatibilities(ordered_ids, rules))
    issues.extend(check_duplicate_package_ids(mods))
    unique: dict[str, Issue] = {issue.id: issue for issue in issues}
    severity_rank = {IssueSeverity.ERROR: 0, IssueSeverity.WARNING: 1, IssueSeverity.INFO: 2}
    return sorted(unique.values(), key=lambda issue: (severity_rank[issue.severity], issue.id))

"""Rule conflict detection: cycles, mutual incompatibilities, contradictions.

Feeds the rules page conflict panel and the MCP diagnostic loop. Pure logic —
no I/O — operating on merged per-package rule maps (package id → rules list).
"""

from __future__ import annotations

from collections import defaultdict

from .models import Issue, IssueSeverity, ModRule, RuleType


def detect_rule_conflicts(
    rules_by_package: dict[str, list[ModRule]],
) -> list[Issue]:
    """Detect cycles and cross-package contradictions; no mods dict required."""
    issues: list[Issue] = []

    # ---- dependency graph over loadAfter/loadBefore edges ----
    edges: dict[str, set[str]] = defaultdict(set)
    for package_id, rules in rules_by_package.items():
        for rule in rules:
            if rule.rule_type == RuleType.LOAD_AFTER:
                edges[package_id].add(rule.target_id.lower())
            elif rule.rule_type == RuleType.LOAD_BEFORE:
                edges[rule.target_id.lower()].add(package_id)

    cycles = _find_cycles(dict(edges))
    for index, cycle in enumerate(cycles):
        issues.append(
            Issue(
                id=f"rule-cycle-{index}",
                severity=IssueSeverity.ERROR,
                type="rule_cycle",
                mods=cycle,
                message="规则形成循环依赖：" + " → ".join([*cycle, cycle[0]]),
                evidence="; ".join(cycle),
                suggested_actions=["在规则页移除循环中的一条 loadAfter/loadBefore"],
            )
        )

    # ---- mutual incompatibility declarations ----
    declared: dict[str, set[str]] = defaultdict(set)
    for package_id, rules in rules_by_package.items():
        for rule in rules:
            if rule.rule_type == RuleType.INCOMPATIBLE:
                declared[package_id].add(rule.target_id.lower())

    reported: set[frozenset[str]] = set()
    for package_id, targets in declared.items():
        for target in targets:
            if target not in declared:
                continue
            pair = frozenset({package_id, target})
            if pair in reported:
                continue
            if target in declared.get(package_id, set()) and package_id in declared.get(
                target, set()
            ):
                reported.add(pair)
                issues.append(
                    Issue(
                        id=f"rule-incompatible-{'-'.join(sorted(pair))}",
                        severity=IssueSeverity.WARNING,
                        type="mutual_incompatible",
                        mods=sorted(pair),
                        message="双方互声明不兼容，确认是否互斥冲突",
                        evidence=f"{package_id} ↔ {target}",
                        suggested_actions=["确认两个模组是否真的不能共存；如误报可在规则页移除一条声明"],
                    )
                )

    issues.sort(key=lambda issue: issue.id)
    return issues


def _find_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Enumerate simple cycles with a bounded DFS (Johnson-lite)."""
    cycles: list[list[str]] = []
    visited_global: set[str] = set()

    def dfs(start: str, node: str, path: list[str], in_path: set[str]) -> None:
        if len(path) > 8:
            return
        for nxt in sorted(graph.get(node, ())):
            if nxt == start and len(path) >= 1:
                canonical = min(
                    tuple([*path[i:], *path[:i]]) for i in range(len(path))
                )
                if canonical not in {tuple(c) for c in cycles}:
                    cycles.append(list(canonical))
                continue
            if nxt in in_path or nxt in visited_global:
                continue
            dfs(start, nxt, [*path, nxt], in_path | {nxt})

    for node in sorted(graph):
        if node in visited_global:
            continue
        dfs(node, node, [node], {node})
        visited_global.add(node)
    return cycles[:20]

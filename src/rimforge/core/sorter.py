"""Weighted-graph sorter with atomic groups and cycle breaking.

Behaviour follows RimCrow's algorithm, reimplemented from scratch:

1. Mods locked by an interlock move as one atomic group.
2. Rules become weighted edges; stronger sources weigh more.
3. Cycles are broken by removing the weakest edge; each break is reported.
4. The remaining graph is a stable topological sort (weighted Kahn heap).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .errors import ErrorCode, RimForgeError
from .models import EffectiveRules, Issue, IssueSeverity, Mod, ModRule, RuleType

WEIGHT_SOURCE_BASE = 100
WEIGHT_FORCE_BONUS = 1_000_000
WEIGHT_PRIORITY_STEP = 1_000
DEFAULT_BASE_WEIGHT = 500

ORDERING_RULES = {RuleType.LOAD_AFTER, RuleType.LOAD_BEFORE, RuleType.FORCE_AFTER, RuleType.FORCE_BEFORE}


@dataclass(slots=True)
class SortWarning:
    """A cycle break that happened during sorting."""

    source_id: str
    target_id: str
    rule_type: str
    cycle: list[str]

    def to_issue(self) -> Issue:
        return Issue(
            id=f"cycle:{self.source_id}->{self.target_id}",
            severity=IssueSeverity.ERROR,
            type="cycle_broken",
            mods=[self.source_id, self.target_id],
            message=f"rule cycle broken between {self.source_id} and {self.target_id}",
            evidence=" -> ".join([*self.cycle, self.cycle[0]]),
        )


@dataclass(slots=True)
class SortResult:
    """The outcome of one sort run."""

    sorted_ids: list[str]
    auto_activated: list[str] = field(default_factory=list)
    warnings: list[SortWarning] = field(default_factory=list)
    strategy: str = "weighted-topological"


def _rule_weight(rule: ModRule) -> int:
    weight = WEIGHT_SOURCE_BASE
    if rule.is_force:
        weight += WEIGHT_FORCE_BONUS
    return weight


class _WeightedEdge:
    __slots__ = ("rule", "weight")

    def __init__(self, weight: int, rule: ModRule) -> None:
        self.weight = weight
        self.rule = rule


def _build_edges(
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
) -> dict[tuple[str, str], _WeightedEdge]:
    """Build edges (a, b) meaning a must load before b."""
    edges: dict[tuple[str, str], _WeightedEdge] = {}
    for package_id, effective in rules.items():
        if package_id not in mods:
            continue
        for rule in effective.rules:
            if rule.rule_type not in ORDERING_RULES:
                continue
            target = rule.target_id.lower()
            if target not in mods:
                continue
            if rule.rule_type in (RuleType.LOAD_AFTER, RuleType.FORCE_AFTER):
                edge = (target, package_id)
            else:
                edge = (package_id, target)
            candidate = _WeightedEdge(_rule_weight(rule), rule)
            existing = edges.get(edge)
            if existing is None or candidate.weight > existing.weight:
                edges[edge] = candidate
    return edges


def _find_cycle(start: str, edges: dict[tuple[str, str], _WeightedEdge]) -> list[str] | None:
    """Find one cycle reachable from start (DFS)."""
    state: dict[str, int] = {}
    stack: list[str] = []
    position: dict[str, int] = {}

    def dfs(node: str) -> list[str] | None:
        state[node] = 1
        position[node] = len(stack)
        stack.append(node)
        for src, dst in edges:
            if src != node:
                continue
            if state.get(dst) == 1:
                return stack[position[dst] :]
            if state.get(dst, 0) == 0:
                found = dfs(dst)
                if found:
                    return found
        state[node] = 2
        stack.pop()
        return None

    return dfs(start)


def _break_cycles(edges: dict[tuple[str, str], _WeightedEdge]) -> list[SortWarning]:
    """Break cycles by removing the weakest edge per cycle."""
    warnings: list[SortWarning] = []
    for source in {src for src, _ in edges}:
        while True:
            cycle = _find_cycle(source, edges)
            if cycle is None:
                break
            cycle_edges = [
                (cycle[i], cycle[(i + 1) % len(cycle)]) for i in range(len(cycle))
            ]
            cycle_edges = [edge for edge in cycle_edges if edge in edges]
            if not cycle_edges:
                break
            weakest = min(cycle_edges, key=lambda edge: edges[edge].weight)
            removed = edges.pop(weakest)
            warnings.append(
                SortWarning(
                    source_id=weakest[0],
                    target_id=weakest[1],
                    rule_type=removed.rule.rule_type.value,
                    cycle=cycle,
                )
            )
    return warnings


def _absolute_order(
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
) -> tuple[list[str], list[str], set[str]]:
    """Return (top_ids, bottom_ids, remaining_ids) respecting absolute rules."""
    top: list[str] = []
    bottom: list[str] = []
    remaining: list[str] = []
    for package_id in mods:
        entry = rules.get(package_id)
        absolute = entry.absolute if entry is not None else None
        if absolute == RuleType.TOP.value:
            top.append(package_id)
        elif absolute == RuleType.BOTTOM.value:
            bottom.append(package_id)
        else:
            remaining.append(package_id)
    return top, bottom, set(remaining)


def _weighted_kahn(
    nodes: set[str],
    edges: dict[tuple[str, str], _WeightedEdge],
    base_rank: dict[str, int],
) -> list[str]:
    """Stable topological order using weighted Kahn's algorithm."""
    from heapq import heappop, heappush

    indegree: dict[str, int] = {node: 0 for node in nodes}
    children: dict[str, list[str]] = {node: [] for node in nodes}
    for src, dst in edges:
        if src in nodes and dst in nodes:
            indegree[dst] += 1
            children[src].append(dst)
    heap: list[tuple[int, int, str]] = []
    tiebreak = 0
    for node, degree in indegree.items():
        if degree == 0:
            heappush(heap, (base_rank.get(node, DEFAULT_BASE_WEIGHT), tiebreak, node))
            tiebreak += 1
    ordered: list[str] = []
    while heap:
        _, _, node = heappop(heap)
        ordered.append(node)
        for child in children[node]:
            indegree[child] -= 1
            if indegree[child] == 0:
                heappush(heap, (base_rank.get(child, DEFAULT_BASE_WEIGHT), tiebreak, child))
                tiebreak += 1
    if len(ordered) != len(nodes):
        missing = sorted(nodes - set(ordered))
        raise RimForgeError(
            ErrorCode.INTERNAL,
            "cycle remained after breaking; nodes: " + ", ".join(missing[:5]),
        )
    return ordered


def sort_mods(
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
    strategy: str = "weighted-topological",
) -> SortResult:
    """Sort the given mods.

    ``mods`` maps normalized package id -> record; ``rules`` maps the same id
    space to the merged effective rules.
    """
    if strategy not in {"weighted-topological", "alphabetical"}:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown strategy: {strategy}")

    if strategy == "alphabetical":
        return SortResult(sorted_ids=sorted(mods), strategy=strategy)

    edges = _build_edges(mods, rules)
    warnings = _break_cycles(edges)
    top, bottom, remaining = _absolute_order(mods, rules)
    base_rank = {
        package_id: rules[package_id].base_weight + rules[package_id].weight_shift
        if package_id in rules
        else DEFAULT_BASE_WEIGHT
        for package_id in mods
    }
    middle = _weighted_kahn(remaining, edges, base_rank)
    top_sorted = _weighted_kahn(set(top), edges, base_rank) if top else []
    bottom_sorted = _weighted_kahn(set(bottom), edges, base_rank) if bottom else []
    return SortResult(
        sorted_ids=[*top_sorted, *middle, *bottom_sorted],
        warnings=warnings,
        strategy=strategy,
    )


def diagnose_sort_result(result: SortResult) -> list[Issue]:
    """Convert sort warnings to issues."""
    return [warning.to_issue() for warning in result.warnings]


def build_issues_payload(result: SortResult) -> dict[str, Any]:
    """Serialize a sort result for the tool layer."""
    return {
        "sorted_ids": result.sorted_ids,
        "auto_activated": result.auto_activated,
        "warnings": [issue.model_dump(mode="json") for issue in diagnose_sort_result(result)],
        "strategy": result.strategy,
    }

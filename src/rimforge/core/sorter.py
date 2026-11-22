"""Weighted-graph sorter with atomic groups and cycle breaking.

Behaviour follows RimCrow's algorithm, reimplemented from scratch:

1. Mods locked by an interlock move as one atomic group.
2. Rules become weighted edges; stronger sources weigh more.
3. Cycles are broken by removing the weakest edge; each break is reported.
4. The remaining graph is a stable topological sort (weighted Kahn heap).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .errors import ErrorCode, RimForgeError
from .models import EffectiveRules, Issue, IssueSeverity, Mod, ModRule, RuleType

logger = logging.getLogger(__name__)

WEIGHT_SOURCE_BASE = 100
WEIGHT_FORCE_BONUS = 1_000_000
WEIGHT_PRIORITY_STEP = 1_000
DEFAULT_BASE_WEIGHT = 500

ORDERING_RULES = {RuleType.LOAD_AFTER, RuleType.LOAD_BEFORE, RuleType.FORCE_AFTER, RuleType.FORCE_BEFORE}

# Tier zero(R10):框架层模组恒定最前置。内置清单对齐 RimSort KNOWN_TIER_ZERO_MODS 语义;
# Community-Rules-Database 无 tier 字段(已核对),额外清单走设置 tier_zero_extra(逗号分隔)。
KNOWN_TIER_ZERO_MODS = frozenset(
    {
        "brrainz.harmony",
        "ludeon.rimworld",
        "ludeon.rimworld.royalty",
        "ludeon.rimworld.ideology",
        "ludeon.rimworld.biotech",
        "ludeon.rimworld.anomaly",
        "ludeon.rimworld.odyssey",
        "o21s.prepatcher",
    }
)

# Tier zero 内部规范序:池内通常零约束且权重全等,不加锚时 Kahn 弹出序退化为
# 当前清单序——用户把 Core 拖到 DLC 后时无锚跟随现状。负值锚定
# prepatcher → harmony → core → DLC 按发行序;边约束在 Kahn 中优先于锚,
# 仅作无约束时的平局裁决。(普通节点的平局已统一为当前清单序,见 _weighted_kahn)
CANON_TIER_ZERO_ORDER: tuple[str, ...] = (
    "o21s.prepatcher",
    "brrainz.harmony",
    "ludeon.rimworld",
    "ludeon.rimworld.royalty",
    "ludeon.rimworld.ideology",
    "ludeon.rimworld.biotech",
    "ludeon.rimworld.anomaly",
    "ludeon.rimworld.odyssey",
)
_CANON_TIER_ZERO_BASE = -10_000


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
    """Break cycles by removing the weakest edge per cycle.

    起点按 sorted 遍历:set 迭代序会让同一份规则的破环选择跨进程抽签。"""
    warnings: list[SortWarning] = []
    for source in sorted({src for src, _ in edges}):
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
    order_index: dict[str, int],
) -> list[str]:
    """Stable topological order using weighted Kahn's algorithm.

    平局裁决 = 当前清单序(order_index):rank 相同的节点按输入位置弹出——
    无约束模组保持用户现摆的相对顺序,再点一次排序输出不变(幂等)。
    此前 tie-break 计数器按 set 迭代序发放,跨进程随 PYTHONHASHSEED 抽签,
    是「每次启动自动排序结果都不一样」的根因(tier zero 曾用负锚修过同类坑,
    这次把教训泛化到全部节点)。
    """
    from heapq import heappop, heappush

    _UNPLACED = 1 << 30
    indegree: dict[str, int] = {node: 0 for node in nodes}
    children: dict[str, list[str]] = {node: [] for node in nodes}
    for src, dst in edges:
        if src in nodes and dst in nodes:
            indegree[dst] += 1
            children[src].append(dst)
    heap: list[tuple[int, int, str]] = []
    for node, degree in indegree.items():
        if degree == 0:
            heappush(
                heap,
                (base_rank.get(node, DEFAULT_BASE_WEIGHT), order_index.get(node, _UNPLACED), node),
            )
    ordered: list[str] = []
    while heap:
        _, _, node = heappop(heap)
        ordered.append(node)
        for child in children[node]:
            indegree[child] -= 1
            if indegree[child] == 0:
                heappush(
                    heap,
                    (base_rank.get(child, DEFAULT_BASE_WEIGHT), order_index.get(child, _UNPLACED), child),
                )
    if len(ordered) != len(nodes):
        missing = sorted(nodes - set(ordered))
        raise RimForgeError(
            ErrorCode.INTERNAL,
            "cycle remained after breaking; nodes: " + ", ".join(missing[:5]),
        )
    return ordered


def _propagation_sizes(edges: dict[tuple[str, str], _WeightedEdge]) -> dict[str, int]:
    """每个节点的传递闭包大小(沿边可达的下游数量)。"""
    children: dict[str, set[str]] = {}
    for src, dst in edges:
        children.setdefault(src, set()).add(dst)
    sizes: dict[str, int] = {}

    def closure_size(node: str, seen: set[str]) -> int:
        if node in sizes:
            return sizes[node]
        if node in seen:
            return 0
        seen.add(node)
        total = 0
        for child in children.get(node, ()):
            total += 1 + closure_size(child, seen)
        seen.discard(node)
        sizes[node] = total
        return total

    for node in list(children):
        closure_size(node, set())
    return sizes


def apply_interlocks(sorted_ids: list[str], chains: list[list[str]]) -> list[str]:
    """Keep every interlock chain contiguous, at its earliest sorted position.

    The chain's internal order is preserved. Chains with fewer than two active
    members are ignored; disabled members are simply left out.
    """
    result = list(sorted_ids)
    for chain in chains:
        members = [pid for pid in chain if pid in result]
        if len(members) < 2:
            continue
        first = min(result.index(pid) for pid in members)
        insert_at = sum(1 for pid in result[:first] if pid not in members)
        remaining = [pid for pid in result if pid not in members]
        remaining[insert_at:insert_at] = members
        result = remaining
    return result


def sort_mods(
    mods: dict[str, Mod],
    rules: dict[str, EffectiveRules],
    strategy: str = "weighted-topological",
    tier_zero_extra: list[str] | None = None,
    interlocks: list[list[str]] | None = None,
) -> SortResult:
    """Sort the given mods.

    ``mods`` maps normalized package id -> record; ``rules`` maps the same id
    space to the merged effective rules. ``interlocks`` are groups that must
    stay contiguous after the weighted sort.
    """
    if strategy not in {"weighted-topological", "alphabetical", "classic", "edge-enhanced"}:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown strategy: {strategy}")

    if strategy == "alphabetical":
        ordered = sorted(mods)
        return SortResult(
            sorted_ids=apply_interlocks(ordered, interlocks or []),
            strategy=strategy,
        )

    tier_zero = {
        pid
        for pid in mods
        if pid in KNOWN_TIER_ZERO_MODS
        or pid.lower() in {item.lower() for item in (tier_zero_extra or [])}
    }
    edges = _build_edges(mods, rules)
    logger.debug(
        "排序:策略 %s,%d 个模组,%d 条约束边,tier zero %d 个,连锁组 %d 个,平局按当前清单序",
        strategy, len(mods), len(edges), len(tier_zero), len(interlocks or []),
    )
    if strategy == "classic":
        # RimCrow classic:约束同权传播,顺序只由 tier/绝对规则/基础权重决定
        for edge in edges:
            edges[edge] = _WeightedEdge(1, edges[edge].rule)
    elif strategy == "edge-enhanced":
        # RimCrow edge-enhanced(简化移植):边权叠加 head 的传递闭包大小——
        # 牵连越广的约束越硬,破环时优先保留
        closure = _propagation_sizes(edges)
        for edge, weighted in list(edges.items()):
            edges[edge] = _WeightedEdge(weighted.weight + closure.get(edge[0], 0), weighted.rule)
    warnings = _break_cycles(edges)
    for warning in warnings:
        logger.debug(
            "排序破环:剔除 %s(%s),环 = %s",
            f"{warning.source_id} -> {warning.target_id}",
            warning.rule_type,
            " -> ".join([*warning.cycle, warning.cycle[0]]) if warning.cycle else "?",
        )
    top, bottom, remaining = _absolute_order(mods, rules)
    base_rank = {
        package_id: rules[package_id].base_weight + rules[package_id].weight_shift
        if package_id in rules
        else DEFAULT_BASE_WEIGHT
        for package_id in mods
    }
    for index, package_id in enumerate(CANON_TIER_ZERO_ORDER):
        if package_id in tier_zero:
            base_rank[package_id] = _CANON_TIER_ZERO_BASE + index
    # 平局裁决基准 = 当前清单序(bridge 构建的 mods dict 即前端实时序):
    # 无约束模组保持现摆顺序,排序幂等,不再跨进程抽签
    order_index = {pid: index for index, pid in enumerate(mods)}
    middle = remaining - tier_zero
    top_zero = _weighted_kahn(tier_zero, edges, base_rank, order_index) if tier_zero else []
    middle_sorted = _weighted_kahn(middle, edges, base_rank, order_index)
    top_sorted = _weighted_kahn(set(top) - tier_zero, edges, base_rank, order_index) if top else []
    bottom_sorted = _weighted_kahn(set(bottom), edges, base_rank, order_index) if bottom else []
    ordered = [*top_zero, *top_sorted, *middle_sorted, *bottom_sorted]
    return SortResult(
        sorted_ids=apply_interlocks(ordered, interlocks or []),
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

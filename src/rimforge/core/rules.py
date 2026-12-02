"""Rule merging: user > community > native(About) > dynamic > workshop > builtin.

目标语义对齐 RimSort(R10/R13 冻结项):**About < Community < User**,用户规则默认
覆盖一切;内置/工坊/动态为 RimForge 内部来源,排在原生之下。来源优先级可通过
:datafunc:`set_source_priority` 在运行时调整(设置页/规则页写入)。
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .errors import ErrorCode, RimForgeError
from .models import EffectiveRules, Mod, ModRule, RuleSource, RuleType

# 默认强度(弱 → 强):builtin 0 / workshop 1 / dynamic 2 / native 3 / community 4 / user 5
_DEFAULT_SOURCE_STRENGTH: dict[RuleSource, int] = {
    RuleSource.BUILTIN: 0,
    RuleSource.WORKSHOP: 1,
    RuleSource.DYNAMIC: 2,
    RuleSource.NATIVE: 3,
    RuleSource.COMMUNITY: 4,
    RuleSource.USER: 5,
}

# 运行时可覆盖的优先级(R13 来源优先级可调);键为 RuleSource 值字符串,越靠后越强
_SOURCE_PRIORITY_OVERRIDE: list[str] | None = None


def set_source_priority(order: list[str]) -> None:
    """按"弱 → 强"顺序设置来源优先级;空列表 = 恢复默认。"""
    global _SOURCE_PRIORITY_OVERRIDE
    _SOURCE_PRIORITY_OVERRIDE = [str(item).lower() for item in order if str(item).strip()] or None


def _strength(source: RuleSource) -> int:
    if _SOURCE_PRIORITY_OVERRIDE:
        order = _SOURCE_PRIORITY_OVERRIDE
        if source.value in order:
            return order.index(source.value)
        return -1
    return _DEFAULT_SOURCE_STRENGTH[source]

ABSOLUTE_RULES = {RuleType.TOP, RuleType.BOTTOM}


def merge_rules(
    package_id: str,
    rule_sets: Iterable[Iterable[ModRule]],
) -> EffectiveRules:
    """Merge rule sets into one effective rule set for a package."""
    merged: dict[tuple[str, RuleType], ModRule] = {}
    weight_shift = 0
    base_weight = 500
    absolute: str | None = None
    absolute_strength = -1
    for rule_set in rule_sets:
        for rule in rule_set:
            if rule.rule_type in ABSOLUTE_RULES:
                strength = _strength(rule.source)
                if strength >= absolute_strength:
                    absolute_strength = strength
                    absolute = rule.rule_type.value
                continue
            if rule.rule_type.value == "weight_shift":
                weight_shift += _shift_value(rule)
                continue
            key = (rule.target_id, rule.rule_type)
            existing = merged.get(key)
            if existing is None or _strength(rule.source) >= _strength(existing.source):
                merged[key] = rule
    return EffectiveRules(
        package_id=package_id,
        rules=sorted(
            merged.values(), key=lambda rule: (rule.rule_type.value, rule.target_id)
        ),
        base_weight=base_weight,
        weight_shift=weight_shift,
        absolute=absolute,
    )


def _shift_value(rule: ModRule) -> int:
    try:
        return int(rule.comment or 0)
    except ValueError as exc:
        raise RimForgeError(
            ErrorCode.INVALID_ARGUMENT,
            f"invalid weight shift for {rule.target_id}",
        ) from exc


def rules_from_mod(mod: Mod) -> list[ModRule]:
    """Derive native (About.xml) rules from a mod record."""
    rules: list[ModRule] = []
    for target in mod.load_after:
        rules.append(
            ModRule(
                target_id=target,
                rule_type=RuleType.LOAD_AFTER,
                source=RuleSource.NATIVE,
            )
        )
    for target in mod.load_before:
        rules.append(
            ModRule(
                target_id=target,
                rule_type=RuleType.LOAD_BEFORE,
                source=RuleSource.NATIVE,
            )
        )
    for target in mod.incompatible_with:
        rules.append(
            ModRule(
                target_id=target,
                rule_type=RuleType.INCOMPATIBLE,
                source=RuleSource.NATIVE,
            )
        )
    return rules


def parse_community_rules(payload: dict[str, Any]) -> dict[str, list[ModRule]]:
    """Parse the RimSort community-rules JSON schema.

    Accepted shape (either is fine):
    ``{"rules": {pkg: {loadAfter: {target: {...}}}}}`` or the same with the
    rules object at the root.
    """
    raw = payload.get("rules", payload)
    if not isinstance(raw, dict):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "community rules payload must be an object")
    # 第一遍:分别收集 loadBottom/loadTop 的冲突锚点。
    # - 别人 loadAfter X(要排在 X 之后)→ 与 X 的 loadBottom 冲突(RJW 被
    #   几十个附属模组 loadAfter,却被社区库钉末尾→刷 load_after_violated)
    # - 别人 loadBefore X(要排在 X 之前)→ 与 X 的 loadTop 冲突
    # 反过来不算:RocketMan 是一群性能补丁的 loadBefore 锚点,它自己沉底
    # 是社区库本意,不能因为被 loadBefore 引用就丢掉 loadBottom。
    after_targets: set[str] = set()
    before_targets: set[str] = set()
    for entry in raw.values():
        if not isinstance(entry, dict):
            continue
        for key, bucket in (("loadAfter", after_targets), ("loadBefore", before_targets)):
            targets = entry.get(key)
            if isinstance(targets, dict):
                bucket.update(str(target).strip().lower() for target in targets)

    result: dict[str, list[ModRule]] = {}
    for package_id, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        rules: list[ModRule] = []
        for key, rule_type in (
            ("loadAfter", RuleType.LOAD_AFTER),
            ("loadBefore", RuleType.LOAD_BEFORE),
            ("incompatibleWith", RuleType.INCOMPATIBLE),
        ):
            targets = entry.get(key)
            if not isinstance(targets, dict):
                continue
            for target, meta in targets.items():
                comment = ""
                if isinstance(meta, dict):
                    comment = str(meta.get("comment", ""))
                rules.append(
                    ModRule(
                        target_id=target,
                        rule_type=rule_type,
                        source=RuleSource.COMMUNITY,
                        comment=comment,
                    )
                )
        for key, rule_type in (("loadTop", RuleType.TOP), ("loadBottom", RuleType.BOTTOM)):
            meta = entry.get(key)
            if not isinstance(meta, dict) or not meta.get("value"):
                continue
            pid = str(package_id).strip().lower()
            # 只在绝对规则与别人对该包的相对声明冲突时丢弃
            conflict = before_targets if rule_type == RuleType.TOP else after_targets
            if pid in conflict:
                continue
            rules.append(ModRule(target_id=package_id, rule_type=rule_type, source=RuleSource.COMMUNITY))
        if rules:
            result[package_id.lower()] = rules
    return result

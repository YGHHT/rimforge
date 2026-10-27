"""Rule merging: native > community > user > dynamic > workshop > builtin.

The merge chain follows RimCrow's precedence: stronger sources override weaker
ones for the same (package, target, rule_type) triple.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .errors import ErrorCode, RimForgeError
from .models import EffectiveRules, Mod, ModRule, RuleSource, RuleType

SOURCE_STRENGTH: dict[RuleSource, int] = {
    RuleSource.BUILTIN: 0,
    RuleSource.WORKSHOP: 1,
    RuleSource.DYNAMIC: 2,
    RuleSource.USER: 3,
    RuleSource.COMMUNITY: 4,
    RuleSource.NATIVE: 5,
}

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
                strength = SOURCE_STRENGTH[rule.source]
                if strength >= absolute_strength:
                    absolute_strength = strength
                    absolute = rule.rule_type.value
                continue
            if rule.rule_type.value == "weight_shift":
                weight_shift += _shift_value(rule)
                continue
            key = (rule.target_id, rule.rule_type)
            existing = merged.get(key)
            if existing is None or SOURCE_STRENGTH[rule.source] >= SOURCE_STRENGTH[existing.source]:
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
            if isinstance(meta, dict) and meta.get("value"):
                rules.append(
                    ModRule(target_id=package_id, rule_type=rule_type, source=RuleSource.COMMUNITY)
                )
        if rules:
            result[package_id.lower()] = rules
    return result

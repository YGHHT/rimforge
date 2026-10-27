"""Package token helpers.

RimWorld package ids are case-insensitive. A profile may contain several
instances of the same package id from different sources, so the sorter needs a
stable token that also encodes the source.
"""

from __future__ import annotations

from .models import ModSource

SOURCE_SUFFIX: dict[ModSource, str] = {
    ModSource.WORKSHOP: "_steam",
    ModSource.LOCAL: "_local",
    ModSource.SELF: "_self",
}
SUFFIX_SOURCE: dict[str, ModSource] = {value: key for key, value in SOURCE_SUFFIX.items()}


def normalize_package_id(raw: str) -> str:
    """Normalize a package id for comparison."""
    return raw.strip().lower()


def to_token(package_id: str, source: ModSource) -> str:
    """Build a source-qualified token; core mods stay unqualified."""
    normalized = normalize_package_id(package_id)
    suffix = SOURCE_SUFFIX.get(source, "")
    return f"{normalized}{suffix}"


def split_token(token: str) -> tuple[str, ModSource | None]:
    """Split a source-qualified token back into (package_id, source)."""
    normalized = normalize_package_id(token)
    for suffix, source in SUFFIX_SOURCE.items():
        if normalized.endswith(suffix):
            return normalized[: -len(suffix)], source
    return normalized, None

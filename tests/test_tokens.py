from __future__ import annotations

from rimforge.core.models import ModSource
from rimforge.core.tokens import normalize_package_id, split_token, to_token


def test_normalize_package_id() -> None:
    assert normalize_package_id("  Ludeon.RimWorld  ") == "ludeon.rimworld"


def test_to_token_workshop() -> None:
    assert to_token("Author.Mod", ModSource.WORKSHOP) == "author.mod_steam"


def test_to_token_local() -> None:
    assert to_token("Author.Mod", ModSource.LOCAL) == "author.mod_local"


def test_to_token_core_has_no_suffix() -> None:
    assert to_token("Ludeon.RimWorld", ModSource.CORE) == "ludeon.rimworld"


def test_split_token_roundtrip() -> None:
    for source in (ModSource.WORKSHOP, ModSource.LOCAL, ModSource.SELF):
        package_id, parsed = split_token(to_token("a.b", source))
        assert package_id == "a.b"
        assert parsed is source


def test_split_token_plain() -> None:
    assert split_token("a.b") == ("a.b", None)

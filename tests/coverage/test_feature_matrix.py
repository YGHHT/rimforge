"""Feature coverage gate.

Run with RIMF_FEATURE_GATE=1 after `rimforge inventory` to enforce that every
extracted surface has an explicit disposition.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

INVENTORY = Path(__file__).resolve().parents[2] / "inventory"
ALLOWED = {"keep", "merge", "drop", "defer"}


def _load(name: str) -> dict[str, Any]:
    path = INVENTORY / name
    if not path.exists():
        pytest.skip(f"missing {path}; run `rimforge inventory` first")
    return json.loads(path.read_text(encoding="utf-8"))


def test_domains_have_disposition() -> None:
    if os.environ.get("RIMF_FEATURE_GATE") != "1":
        pytest.skip("feature gate disabled")
    union = _load("features_union.json")
    assert union["domains"]
    for domain in union["domains"]:
        assert domain["disposition"] in ALLOWED, domain
        assert domain["sources"], domain


def test_every_api_method_has_disposition() -> None:
    if os.environ.get("RIMF_FEATURE_GATE") != "1":
        pytest.skip("feature gate disabled")
    rimcrow = _load("rimcrow.json")
    union = _load("features_union.json")
    dispositions = union["api_dispositions"]
    missing = [method["name"] for method in rimcrow["api_methods"] if method["name"] not in dispositions]
    assert not missing, f"unmapped API methods: {missing[:20]}"


def test_formats_and_projects_present() -> None:
    if os.environ.get("RIMF_FEATURE_GATE") != "1":
        pytest.skip("feature gate disabled")
    rimcrow = _load("rimcrow.json")
    rimsort = _load("rimsort.json")
    bettermodsort = _load("bettermodsort.json")
    assert len(rimcrow["formats"]) >= 9
    assert rimsort["views"] and rimsort["controllers"] and rimsort["services"]
    assert bettermodsort["enrichers"] and bettermodsort["hooks"]

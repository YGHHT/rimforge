"""多人兼容检测 + 工坊 DB 构建器单测。"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest

from rimforge.core.errors import ErrorCode, RimForgeError
from rimforge.services.db_builder import (
    build_from_installed,
    compare_databases,
    load_database_file,
    merge_databases,
)
from rimforge.services.multiplayer_compat import (
    extract_mp_compat_package_ids,
    normalize_mp_package_id,
    normalize_status,
)

# ---- 多人兼容 ----

def test_normalize_mp_package_id_strips_instance_suffixes() -> None:
    assert normalize_mp_package_id(" RWMT.Multiplayer_Steam ") == "rwmt.multiplayer"
    assert normalize_mp_package_id("some.mod_local") == "some.mod"
    assert normalize_mp_package_id(None) == ""


def test_normalize_status_bounds() -> None:
    assert normalize_status(3) == 3
    assert normalize_status("4") == 4
    assert normalize_status(0) == 0
    assert normalize_status(9) == 0
    assert normalize_status("bad") == 0


def test_extract_mp_compat_package_ids_from_zip() -> None:
    buffer = io.BytesIO()
    cs_source = (
        "namespace X {\n"
        '  MpCompatFor("vanity.framework");\n'
        "  MpCompatFor(@\"ve.nuity\ndev\");\n"  # 逐字字符串:真实换行
        '  MpCompatFor("esc\\taped");\n'  # 普通字符串:\t 转义
        "}"
    )
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Multiplayer-Compatibility-master/Source/SomePatch.cs", cs_source)
        archive.writestr(
            "Multiplayer-Compatibility-master/Other/NotScanned.cs",
            'MpCompatFor("should.not.appear");',
        )
        archive.writestr("Multiplayer-Compatibility-master/README.md", 'MpCompatFor("nope")')
    ids = extract_mp_compat_package_ids(buffer.getvalue())
    assert "vanity.framework" in ids
    assert "ve.nuity\ndev" in ids  # 逐字字符串保留真实换行
    assert "esc\taped" in ids  # unicode_escape 解码 \t
    assert "should.not.appear" not in ids
    assert "nope" not in ids


# ---- 工坊 DB 构建器 ----

def test_compare_databases_reports_both_directions() -> None:
    db_a = {"database": {"a.mod": {"dependencies": ["shared.dep", "only.a"]}, "b.mod": {"dependencies": []}}}
    db_b = {"database": {"a.mod": {"dependencies": ["shared.dep", "only.b"]}, "b.mod": {"dependencies": []}}}
    report = compare_databases(db_a, db_b)
    assert report["discrepancy_count"] == 1
    detail = report["details"][0]
    assert detail["package_id"] == "a.mod"
    assert detail["only_in_a"] == ["only.a"]
    assert detail["only_in_b"] == ["only.b"]
    # dict 形式依赖与 list 形式等价(取键集)
    db_c = {"database": {"a.mod": {"dependencies": {"shared.dep": "", "only.b": ""}}}}
    report2 = compare_databases(db_a, db_c)
    assert report2["details"][0]["only_in_b"] == ["only.b"]


def test_merge_databases_recursion_and_exceptions() -> None:
    db_a = {
        "database": {
            "a.mod": {
                "name": "A",
                "loadAfter": ["old"],
                "nested": {"keep": 1, "swap": "old-value"},
            },
            "b.mod": {"name": "B"},
        },
        "external_time_updated": 123,
    }
    db_b = {
        "database": {
            "a.mod": {"name": "A2", "loadAfter": ["new"], "nested": {"swap": "new-value", "extra": True}},
            "c.mod": {"name": "C"},
        },
        "external_time_updated": 456,
    }
    merged = merge_databases(db_a, db_b)
    # 普通键递归更新
    assert merged["database"]["a.mod"]["name"] == "A2"
    assert merged["database"]["a.mod"]["nested"] == {"keep": 1, "swap": "new-value", "extra": True}
    # 例外键整键替换,不递归
    assert merged["database"]["a.mod"]["loadAfter"] == ["new"]
    # purge 键丢弃
    assert "external_time_updated" not in merged
    # B 独有条目进入结果
    assert merged["database"]["c.mod"]["name"] == "C"


def test_build_from_installed_only_workshop(tmp_path: Path) -> None:
    mods = [
        {"package_id": "ws.mod", "name": "WS", "source": "workshop", "path": str(tmp_path / "123456"), "author": "me", "dependencies": ["dep.one"]},
        {"package_id": "local.mod", "name": "Local", "source": "local", "path": str(tmp_path / "local"), "dependencies": []},
    ]
    database = build_from_installed(mods)
    assert set(database["database"].keys()) == {"ws.mod"}
    entry = database["database"]["ws.mod"]
    assert entry["steamId"] == "123456"
    assert entry["url"].endswith("id=123456")
    assert entry["dependencies"] == {"dep.one": ""}


def test_load_database_file_validation(tmp_path: Path) -> None:
    with pytest.raises(RimForgeError) as missing:
        load_database_file(str(tmp_path / "missing.json"))
    assert missing.value.code is ErrorCode.NOT_FOUND
    bad = tmp_path / "bad.json"
    bad.write_text("[]", encoding="utf-8")
    with pytest.raises(RimForgeError) as invalid:
        load_database_file(str(bad))
    assert invalid.value.code is ErrorCode.INVALID_ARGUMENT
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"database": {"a": {"name": "A"}}}), encoding="utf-8")
    assert load_database_file(str(good))["database"]["a"]["name"] == "A"

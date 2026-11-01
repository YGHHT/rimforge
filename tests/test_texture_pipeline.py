"""贴图管线核心规则单测:分桶/缩放回退/批次/选项清洗/计划投影。"""

from __future__ import annotations

from pathlib import Path

import pytest

from rimforge.services.texture_pipeline import (
    DEFAULT_OPTIONS,
    SCALE_STEPS,
    TexturePipeline,
    build_batches,
    entry_needs_action,
    inspect_png_header,
    inspect_source_image,
    outside_recommended_range,
    pick_scale_percent,
    sanitize_options,
    scale_step_candidates,
    supported_scale_percents,
)


def test_supported_scale_percents_divisibility() -> None:
    # 512 只能被 25/50/75 的分母整除(20/40/60 需要整除 20/10/20)
    assert supported_scale_percents(512, 512) == (25, 50, 75)
    # 500 可整除 20(÷20=25)与 50(÷8),不可整除 25(÷16)
    assert 20 in supported_scale_percents(500, 500)
    assert 25 not in supported_scale_percents(500, 500)


def test_pick_scale_percent_min_clarity_ladder() -> None:
    # 512 最短边,最小清晰度 128:50%(=256) 即达标
    assert pick_scale_percent(512, 512, (50, 60, 75, 80), 128) == 50
    # 最小清晰度 300:50%(256)不达标,回退 60%(307)达标
    assert pick_scale_percent(512, 512, (50, 60, 75, 80), 300) == 60
    # 最小清晰度 500:所有步都低于下限 → None(保留原尺寸)
    assert pick_scale_percent(512, 512, (50, 60, 75, 80), 500) is None


def test_scale_step_candidates_starts_at_preferred() -> None:
    options = {"scale_factor": 0.5}
    index = SCALE_STEPS.index(50)
    assert scale_step_candidates(options) == SCALE_STEPS[index:]
    assert scale_step_candidates({"scale_factor": 1.0}) == ()


def test_entry_needs_action_modes() -> None:
    up_to_date = {"output_exists": True, "is_mask": False, "scale_percent": 50}
    missing = {"output_exists": False, "is_mask": False, "scale_percent": 50}
    mask = {"output_exists": True, "is_mask": True, "scale_percent": None}
    plain = {"output_exists": True, "is_mask": False, "scale_percent": None}
    assert not entry_needs_action(up_to_date, "all_skip_existing")
    assert entry_needs_action(missing, "all_skip_existing")
    # scaled_only_overwrite:遮罩恒重生成,缩放项重生成,原尺寸非遮罩跳过
    assert entry_needs_action(mask, "scaled_only_overwrite")
    assert entry_needs_action(up_to_date, "scaled_only_overwrite")
    assert not entry_needs_action(plain, "scaled_only_overwrite")
    # all_overwrite:一律重做
    assert entry_needs_action(plain, "all_overwrite")


def test_build_batches_grouping_and_order() -> None:
    entries = [
        {"needs_action": True, "overwrite_existing": False, "scale_percent": 50},
        {"needs_action": True, "overwrite_existing": True, "scale_percent": 50},
        {"needs_action": True, "overwrite_existing": True, "scale_percent": None},
        {"needs_action": False, "overwrite_existing": True, "scale_percent": 20},
    ]
    batches = build_batches(entries, batch_size=2)
    # 原尺寸批次先行;同 scale 内覆盖批次优先
    assert [batch["scale_percent"] for batch in batches] == [None, 50, 50]
    assert batches[0]["overwrite_existing"] is True
    assert batches[1]["overwrite_existing"] is True
    assert batches[2]["overwrite_existing"] is False


def test_sanitize_options_fallbacks() -> None:
    clean = sanitize_options(
        {"output_format": "zstd", "scale_factor": 0.5, "unknown_key": 1, "max_size": 256}
    )
    assert clean["output_format"] == "zstd"
    assert clean["scale_factor"] == 0.5
    assert clean["max_size"] == 256
    assert "unknown_key" not in clean
    # 非法缩放比例回退为不缩放;非法枚举回退默认
    assert sanitize_options({"scale_factor": 0.33})["scale_factor"] == 1.0
    assert sanitize_options({"process_mode": "bogus"})["process_mode"] == (
        DEFAULT_OPTIONS["process_mode"]
    )
    assert sanitize_options({"output_format": "png"})["output_format"] == "dds"
    assert sanitize_options({"max_size": "not-a-number"}) == DEFAULT_OPTIONS


def test_outside_recommended_range() -> None:
    assert outside_recommended_range(64, 256, skip_small=True, min_dimension=128, max_source_dimension=2048)
    assert outside_recommended_range(256, 4096, skip_small=True, min_dimension=128, max_source_dimension=2048)
    assert not outside_recommended_range(256, 512, skip_small=True, min_dimension=128, max_source_dimension=2048)
    # 关闭保护后不再判超范围
    assert not outside_recommended_range(64, 64, skip_small=False, min_dimension=128, max_source_dimension=2048)


def test_inspect_png_header(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    from PIL import Image

    rgba = tmp_path / "rgba.png"
    Image.new("RGBA", (64, 32), (255, 0, 0, 128)).save(rgba)
    info = inspect_png_header(rgba)
    assert info is not None
    assert info["width"] == 64 and info["height"] == 32
    assert info["has_alpha"] is True
    assert info["image_format"] == "PNG"
    rgb = tmp_path / "rgb.png"
    Image.new("RGB", (10, 20)).save(rgb)
    rgb_info = inspect_source_image(rgb)
    assert rgb_info["has_alpha"] is False
    assert inspect_png_header(tmp_path / "missing.png") is None


def _write_png(path: Path, size: tuple[int, int], color: tuple[int, int, int, int]) -> None:
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, color).save(path)


def test_project_entries_bucketing(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    mod = tmp_path / "mod"
    _write_png(mod / "Textures" / "a.png", (512, 512), (255, 0, 0, 255))
    _write_png(mod / "Textures" / "sub" / "b_m.png", (256, 256), (0, 255, 0, 255))
    _write_png(mod / "Textures" / "tiny.png", (64, 64), (0, 0, 255, 255))
    _write_png(mod / "Source" / "draft.png", (512, 512), (0, 0, 0, 255))
    pipeline = TexturePipeline(tmp_path / "data")
    options = {
        **DEFAULT_OPTIONS,
        "scale_factor": 0.5,
        "max_size": 128,
        "process_mode": "scaled_only_overwrite",
    }
    sources = pipeline.collect_source_files(mod)
    # Source/ 目录永不进入扫描;os.walk 先同级文件后子目录
    assert [rel for _src, rel, _stat in sources] == [
        "Textures/a.png",
        "Textures/tiny.png",
        "Textures/sub/b_m.png",
    ]
    entries = pipeline.project_entries(sources, mod, options, {})
    by_rel = {entry["rel_path"]: entry for entry in entries}
    # 普通图:按首选 50% 缩放,plan_kind=scaled
    assert by_rel["Textures/a.png"]["scale_percent"] == 50
    assert by_rel["Textures/a.png"]["plan_kind"] == "scaled"
    assert by_rel["Textures/a.png"]["needs_action"] is True
    # 遮罩:恒原尺寸 + 恒重生成
    assert by_rel["Textures/sub/b_m.png"]["is_mask"] is True
    assert by_rel["Textures/sub/b_m.png"]["scale_percent"] is None
    assert by_rel["Textures/sub/b_m.png"]["plan_label"] == "遮罩贴图不缩放"
    assert by_rel["Textures/sub/b_m.png"]["needs_action"] is True
    # 过小图:超范围不缩放,但 scaled_only_overwrite 下不重做
    assert by_rel["Textures/tiny.png"]["plan_label"] == "超范围不缩放"
    assert by_rel["Textures/tiny.png"]["needs_action"] is False


def test_project_entries_incremental_skips_existing(tmp_path: Path) -> None:
    mod = tmp_path / "mod"
    _write_png(mod / "Textures" / "a.png", (512, 512), (255, 0, 0, 255))
    pipeline = TexturePipeline(tmp_path / "data")
    options = {**DEFAULT_OPTIONS, "scale_factor": 0.5, "process_mode": "all_skip_existing"}
    # output_stats 以 rel path 为键
    output_stats = {"Textures/a.dds": {"size": 10, "mtime_ns": 1, "format": "dds"}}
    sources = pipeline.collect_source_files(mod)
    entries = pipeline.project_entries(sources, mod, options, output_stats)
    assert entries[0]["needs_action"] is False
    # 换 zstd 输出格式后,同名 zstd 输出不存在 → 需要生成
    options_zstd = {**options, "output_format": "zstd"}
    entries = pipeline.project_entries(sources, mod, options_zstd, {})
    assert entries[0]["output_rel_path"] == "Textures/a.dds.zstd"
    assert entries[0]["needs_action"] is True


def test_todds_status_empty(tmp_path: Path) -> None:
    pipeline = TexturePipeline(tmp_path / "data")
    status = pipeline.todds_status()
    assert status["installed"] is False
    assert status["path"] == ""


def test_clean_orphan_detection(tmp_path: Path) -> None:
    mod = tmp_path / "mod"
    _write_png(mod / "Textures" / "a.png", (32, 32), (255, 0, 0, 255))
    (mod / "Textures" / "a.dds").write_bytes(b"dds")
    (mod / "Textures" / "orphan.dds").write_bytes(b"dds")
    (mod / "Textures" / "old.dds.zstd").write_bytes(b"zstd")
    pipeline = TexturePipeline(tmp_path / "data")
    preview = pipeline.clean_preview([mod], include_zstd=True, orphans_only=True)
    rels = {item["rel_path"] for item in preview["items"]}
    assert rels == {"Textures/orphan.dds", "Textures/old.dds.zstd"}
    result = pipeline.clean_execute([mod], include_zstd=True, orphans_only=True)
    assert result["deleted"] == 2
    assert (mod / "Textures" / "a.dds").exists()

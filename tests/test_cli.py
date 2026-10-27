from __future__ import annotations

from rimforge.cli import main


def test_doctor_exits_zero(capsys) -> None:
    assert main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "rimforge" in out
    assert "python" in out


def test_mcp_config_contains_both_transports(capsys) -> None:
    assert main(["mcp-config", "--port", "18971"]) == 0
    out = capsys.readouterr().out
    assert "stdio" in out
    assert "http://127.0.0.1:18971/mcp" in out

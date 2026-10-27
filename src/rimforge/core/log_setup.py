"""Application logging: console + rotating file under ``data/logs``.

RimForge previously had no structured logging at all; everything printed or
silently vanished. ``setup_logging`` gives both the desktop app and MCP
subsystems one canonical logger hierarchy with a rotating file handler.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR_NAME = "logs"
LOG_FILE_NAME = "rimforge.log"
_MAX_BYTES = 5 * 1024 * 1024
_BACKUP_COUNT = 3

_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"

_configured = False


def setup_logging(data_root: Path, *, debug: bool = False) -> Path:
    """Configure the root logger once; return the log file path."""
    global _configured
    log_dir = data_root / LOG_DIR_NAME
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / LOG_FILE_NAME

    root = logging.getLogger()
    if _configured:
        root.setLevel(logging.DEBUG if debug else logging.INFO)
        return log_path

    level = logging.DEBUG if debug else logging.INFO
    root.setLevel(level)
    formatter = logging.Formatter(_FORMAT)

    console = logging.StreamHandler(sys.stderr)
    console.setLevel(level)
    console.setFormatter(formatter)
    root.addHandler(console)

    file_handler = RotatingFileHandler(
        log_path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    # Noisy third-party loggers stay at WARNING even in debug mode.
    for noisy in ("urllib3", "httpx", "websockets", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True
    logging.getLogger(__name__).info("logging initialised at %s", log_path)
    return log_path


def set_debug(debug: bool) -> None:
    """Flip console/file verbosity at runtime (settings page → dev tab)."""
    logging.getLogger().setLevel(logging.DEBUG if debug else logging.INFO)

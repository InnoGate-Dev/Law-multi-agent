"""
Centralized logging configuration for the law-agent ai-agent application.

Usage in any module:
    from core.logger import get_logger
    logger = get_logger(__name__)
    logger.info("Something happened")

Log level is controlled by the LOG_LEVEL environment variable (default: DEBUG).
Logs are emitted to stdout and to a rotating file at logs/app.log.
"""

import logging
import logging.handlers
import os
import sys
from pathlib import Path

# ── Constants ────────────────────────────────────────────────────────────────
_ROOT_LOGGER_NAME = "law_agent"
_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
_LOG_FILE = _LOG_DIR / "app.log"
_MAX_BYTES = 5 * 1024 * 1024   # 5 MB per file
_BACKUP_COUNT = 3               # keep up to 3 rotated files


def _resolve_level() -> int:
    """Return the log level from the LOG_LEVEL env var, defaulting to DEBUG."""
    raw = os.getenv("LOG_LEVEL", "DEBUG").upper()
    level = getattr(logging, raw, None)
    if not isinstance(level, int):
        level = logging.DEBUG
    return level


def _configure_root() -> None:
    """Configure the root 'law_agent' logger exactly once."""
    root = logging.getLogger(_ROOT_LOGGER_NAME)
    if root.handlers:
        # Already configured; nothing to do.
        return

    level = _resolve_level()
    root.setLevel(level)

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # ── Console handler ───────────────────────────────────────────────────────
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root.addHandler(console_handler)

    # ── Rotating file handler ─────────────────────────────────────────────────
    try:
        _LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            _LOG_FILE,
            maxBytes=_MAX_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError as exc:
        root.warning("Could not create log file handler: %s", exc)


def get_logger(name: str) -> logging.Logger:
    """
    Return a logger namespaced under 'law_agent'.

    Args:
        name: Typically pass ``__name__`` from the calling module.

    Returns:
        A :class:`logging.Logger` configured to inherit from the root
        'law_agent' logger.
    """
    _configure_root()
    # Prefix sub-loggers so they inherit the root handler settings.
    if not name.startswith(_ROOT_LOGGER_NAME):
        name = f"{_ROOT_LOGGER_NAME}.{name}"
    return logging.getLogger(name)

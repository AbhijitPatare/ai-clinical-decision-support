"""
Application-wide logging setup.
Uses loguru for structured, readable logs — also backs the audit logging service.
"""
import sys

from loguru import logger

from app.core.config import settings


def configure_logging() -> None:
    logger.remove()
    logger.add(
        sys.stdout,
        level="DEBUG" if settings.DEBUG else "INFO",
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> "
            "- <level>{message}</level>"
        ),
        colorize=True,
    )
    logger.add(
        "logs/app.log",
        rotation="10 MB",
        retention="30 days",
        level="INFO",
        enqueue=True,
    )
    logger.add(
        "logs/audit.log",
        rotation="10 MB",
        retention="1 year",
        level="INFO",
        filter=lambda record: record["extra"].get("audit") is True,
        enqueue=True,
    )


__all__ = ["logger", "configure_logging"]

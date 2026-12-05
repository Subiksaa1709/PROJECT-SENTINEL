import logging
import sys
from app.core.config import get_settings


def configure_logging() -> logging.Logger:
    """Configure structured console logging for Project Sentinel."""
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)

    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
    logger = logging.getLogger("sentinel")
    logger.setLevel(level)
    return logger


logger = configure_logging()

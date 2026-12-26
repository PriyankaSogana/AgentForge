"""
Logging configuration.
"""

import logging

from config.settings import settings


def configure_logging(level: str | None = None) -> None:
    """
    Configure root logging once, using LOG_LEVEL.
    Safe to call repeatedly.
    """

    resolved = getattr(
        logging,
        (level or settings.LOG_LEVEL).upper(),
        logging.INFO,
    )

    root = logging.getLogger()

    if not root.handlers:
        logging.basicConfig(
            level=resolved,
            format=(
                "%(asctime)s %(levelname)s "
                "%(name)s: %(message)s"
            ),
        )
    else:
        root.setLevel(resolved)

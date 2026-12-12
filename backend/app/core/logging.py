import logging
import sys


def configure_logging(*, debug: bool = False) -> None:
    """Configure application logging once without duplicating root handlers."""
    level = logging.DEBUG if debug else logging.INFO
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            stream=sys.stdout,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
    else:
        root_logger.setLevel(level)

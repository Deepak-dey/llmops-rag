"""Logging configuration helper controlled by LOG_LEVEL and LOG_FILE."""

import logging
import os


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the specified name."""
    
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=os.getenv("LOG_LEVEL", "INFO").upper(),
            format="%(asctime)s %(levelname)s %(name)s | %(message)s",
            filename=os.getenv("LOG_FILE") or None
        )
    return logging.getLogger(name)
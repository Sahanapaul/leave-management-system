import logging
import os
from logging.handlers import RotatingFileHandler


def configure_logging(app):
    if app.config.get("TESTING"):
        return

    os.makedirs(app.config["LOG_DIR"], exist_ok=True)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    file_handler = RotatingFileHandler(
        os.path.join(app.config["LOG_DIR"], "api.log"),
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)

    console = logging.StreamHandler()
    console.setFormatter(fmt)

    level = getattr(logging, app.config["LOG_LEVEL"].upper(), logging.INFO)
    app.logger.handlers.clear()
    app.logger.addHandler(file_handler)
    app.logger.addHandler(console)
    app.logger.setLevel(level)

import logging
from logging.handlers import TimedRotatingFileHandler
import os
import time

os.environ.setdefault("TZ", "Asia/Shanghai")
time.tzset()

# 统一 logging 的时间为 localtime
logging.Formatter.converter = time.localtime

GLOBAL_LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(GLOBAL_LOG_DIR, exist_ok=True)


class AppLogger:
    def __init__(self, logger_name: str):
        self.logger_name = logger_name
        self.logger = self._create_logger()

    def _create_logger(self):
        log_filename = os.path.join(GLOBAL_LOG_DIR, f"application_{self.logger_name}.log")

        handler = TimedRotatingFileHandler(
            log_filename,
            when="midnight",
            interval=1,
            backupCount=7,
            encoding="utf-8",
            utc=False
        )
        handler.suffix = "%Y%m%d"
        formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        handler.setFormatter(formatter)

        logger = logging.getLogger(f"{self.logger_name}_logger")
        logger.setLevel(logging.INFO)
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.propagate = False

        return logger

    def info(self, msg: str):
        self.logger.info(msg)

    def error(self, msg: str, exc_info=None):
        self.logger.error(msg, exc_info=exc_info)

    def debug(self, msg: str):
        self.logger.debug(msg)

    def warning(self, msg: str):
        self.logger.warning(msg)
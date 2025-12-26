import logging
from logging.handlers import TimedRotatingFileHandler
import os
import threading
import time
from datetime import datetime, timedelta
import time

os.environ.setdefault("TZ", "Asia/Shanghai")
time.tzset()

# 统一 logging 的时间为 localtime
logging.Formatter.converter = time.localtime

GLOBAL_LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(GLOBAL_LOG_DIR, exist_ok=True)


class AppLogger:
    _heartbeat_started = False
    _heartbeat_lock = threading.Lock()

    def __init__(self, logger_name: str):
        self.logger_name = logger_name
        self.logger = self._create_logger()
        self._start_hourly_heartbeat()  # 关键：启动每日心跳

    def _create_logger(self):
        log_filename = os.path.join(GLOBAL_LOG_DIR, f"{self.logger_name}.log")

        log_handler = TimedRotatingFileHandler(
            log_filename, when="midnight", interval=1,
            backupCount=7, encoding="utf-8", utc=False
        )
        log_handler.suffix = "%Y%m%d"

        log_formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
        log_handler.setFormatter(log_formatter)

        logger = logging.getLogger(f"{self.logger_name}_logger")
        logger.setLevel(logging.INFO)
        logger.handlers.clear()
        logger.addHandler(log_handler)
        logger.propagate = False

        return logger

    def _start_hourly_heartbeat(self):
        with AppLogger._heartbeat_lock:
            if AppLogger._heartbeat_started:
                return
            AppLogger._heartbeat_started = True

        def heartbeat():
            while True:
                now = datetime.now()
                next_hour = (now + timedelta(hours=1)).replace(
                    minute=0, second=5, microsecond=0
                )
                time.sleep((next_hour - now).total_seconds())
                self.logger.info("[heartbeat] hourly log rollover trigger")

        t = threading.Thread(target=heartbeat, daemon=True, name="log-heartbeat")
        t.start()

    def info(self, msg: str):
        self.logger.info(msg)

    def error(self, msg: str, exc_info=None):
        self.logger.error(msg, exc_info=exc_info)

    def debug(self, msg: str):
        self.logger.debug(msg)

    def warning(self, msg: str):
        self.logger.warning(msg)
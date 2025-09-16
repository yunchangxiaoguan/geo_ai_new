import logging
from logging.handlers import TimedRotatingFileHandler
import os

# 固定全局日志目录
GLOBAL_LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(GLOBAL_LOG_DIR, exist_ok=True)


class AppLogger:
    def __init__(self, logger_name: str):
        """
        初始化日志类
        :param logger_name: 日志名称（会体现在日志文件名）
        """
        self.logger_name = logger_name
        self.logger = self._create_logger()

    def _create_logger(self):
        log_filename = os.path.join(GLOBAL_LOG_DIR, f"application_{self.logger_name}.log")

        log_handler = TimedRotatingFileHandler(
            log_filename, when="midnight", interval=1, backupCount=7, encoding="utf-8"
        )
        log_handler.suffix = "%Y%m%d"

        log_formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
        log_handler.setFormatter(log_formatter)

        logger = logging.getLogger(f"{self.logger_name}_logger")
        logger.setLevel(logging.INFO)
        logger.handlers.clear()  # 避免重复添加 handler
        logger.addHandler(log_handler)
        logger.propagate = False

        return logger

    def info(self, msg: str):
        self.logger.info(msg)

    def error(self, msg: str, exc_info=None):
        """
        :param msg: 日志消息
        :param exc_info: True 或 异常对象，可选，输出完整 traceback
        """
        self.logger.error(msg, exc_info=exc_info)

    def debug(self, msg: str):
        self.logger.debug(msg)

    def warning(self, msg: str):
        self.logger.warning(msg)

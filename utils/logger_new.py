import logging
import json
import os
from logging.handlers import RotatingFileHandler
from typing import Optional


class JsonFormatter(logging.Formatter):
    """JSON 格式化"""
    def format(self, record: logging.LogRecord) -> str:
        log_record = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # 附加 contextual 信息，如 extra 字段
        if record.__dict__.get("extra"):
            log_record.update(record.__dict__.get("extra"))

        return json.dumps(log_record, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    """常规文本格式 """
    default_fmt = "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"

    def __init__(self, fmt: Optional[str] = None):
        super().__init__(fmt or self.default_fmt)


class LoggingManager:
    """可选 JSON / TEXT 格式"""

    _initialized_loggers = {}

    def __init__(
        self,
        name: str,
        level: str = "INFO",
        log_file: Optional[str] = None,
        json_format: bool = False,
        rotation_size_mb: int = 50,
        rotation_backup_count: int = 5,
    ):
        """
        :param name: logger 名
        :param level: 日志级别
        :param log_file: 写入文件路径（可选，不传则只输出到控制台）
        :param json_format: True 使用 JSON 日志，False 使用文本日志
        :param rotation_size_mb: 单日志文件大小（MB）
        :param rotation_backup_count: 轮转数量
        """

        if name in LoggingManager._initialized_loggers:
            self.logger = LoggingManager._initialized_loggers[name]
            return

        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)

        self.logger.propagate = False  # 禁止重复输出

        formatter = JsonFormatter() if json_format else TextFormatter()

        # 控制台 handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # 文件 handler
        if log_file:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)

            file_handler = RotatingFileHandler(
                log_file,
                maxBytes=rotation_size_mb * 1024 * 1024,
                backupCount=rotation_backup_count,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

        LoggingManager._initialized_loggers[name] = self.logger

    # --- 常用快捷方法封装 ---

    def debug(self, msg, **extra):
        self.logger.debug(msg, extra={"extra": extra} if extra else None)

    def info(self, msg, **extra):
        self.logger.info(msg, extra={"extra": extra} if extra else None)

    def warning(self, msg, **extra):
        self.logger.warning(msg, extra={"extra": extra} if extra else None)

    def error(self, msg, **extra):
        self.logger.error(msg, extra={"extra": extra} if extra else None)

    def exception(self, msg, **extra):
        self.logger.exception(msg, extra={"extra": extra} if extra else None)
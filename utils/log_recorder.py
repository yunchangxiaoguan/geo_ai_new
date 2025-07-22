import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

# 自动定位日志目录：log_recorder.py 所在路径的上一级（或上上级），也可自定义
BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

def create_logger(logger_name):
    log_filename = LOG_DIR / f'{logger_name}.log'
    log_handler = TimedRotatingFileHandler(str(log_filename), when='midnight', interval=1, backupCount=7, encoding='utf-8')
    log_handler.suffix = "%Y%m%d"
    log_formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
    log_handler.setFormatter(log_formatter)

    logger = logging.getLogger(f"{logger_name}_logger")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.addHandler(log_handler)
    logger.propagate = False
    return logger


def check_log_file(logger_name):
    log_filename = LOG_DIR / f'{logger_name}.log'
    if not log_filename.exists() or log_filename.stat().st_size == 0:
        create_logger(logger_name)
import logging
import os
from logging.handlers import TimedRotatingFileHandler

LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)


def create_logger(logger_name):
    log_filename = os.path.join(LOG_DIR, f'{logger_name}.log')
    log_handler = TimedRotatingFileHandler(log_filename, when='midnight', interval=1, backupCount=7)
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
    log_filename = os.path.join(LOG_DIR, f'{logger_name}.log')
    if not os.path.exists(log_filename) or os.path.getsize(log_filename) == 0:
        create_logger(logger_name)

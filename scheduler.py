# scheduler.py
import logging
from logging.handlers import RotatingFileHandler
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import subprocess
import os


# ========== 日志配置 ==========
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "scheduler.log")

logger = logging.getLogger("scheduler")
logger.setLevel(logging.INFO)

# 日志文件按大小滚动保存，避免过大
file_handler = RotatingFileHandler(LOG_FILE, maxBytes=5*1024*1024, backupCount=5, encoding="utf-8")
formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)

logger.addHandler(file_handler)


# ========== 定时任务函数 ==========
async def run_auto_standard_jobs():
    try:
        logger.info("开始执行 auto_standard_brand.py")
        subprocess.run(["python", "auto_standard_brand.py"], check=True)
        logger.info("完成 auto_standard_brand.py")

        logger.info("开始执行 auto_standard_product.py")
        subprocess.run(["python", "auto_standard_product.py"], check=True)
        logger.info("完成 auto_standard_product.py")

    except subprocess.CalledProcessError as e:
        logger.error(f"任务执行失败: {e}")
    except Exception as e:
        logger.exception(f"定时任务异常: {e}")


# ========== 调度器 ==========
def start_scheduler():
    scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    # 每天凌晨 12:30 执行
    scheduler.add_job(run_auto_standard_jobs, "cron", hour=0, minute=30)
    scheduler.start()
    logger.info("定时任务调度器已启动")
    return scheduler
import logging
from logging.handlers import RotatingFileHandler
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import subprocess
import os
import time
import asyncio
from datetime import datetime, timedelta
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from config.config import QDRANT_CONFIG


# ========== 日志配置 ==========
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "scheduler.log")

logger = logging.getLogger("scheduler")
logger.setLevel(logging.INFO)
file_handler = RotatingFileHandler(LOG_FILE, maxBytes=5*1024*1024, backupCount=5, encoding="utf-8")
formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

FAILED_DATA_VECTORS_COLLECTION = "geo_vectors_cache"


# ========== 删除旧 collection 的任务 ==========
def delete_yesterday_collection():
    """
    删除 Qdrant 中前一天的 collection，命名规则为 geo_brand_vectors_test_YYYYMMDD
    """
    try:
        # 计算前一天日期
        del_date = (datetime.now() - timedelta(days=3)).strftime("%Y%m%d")
        delete_filter = rest.Filter(
            must=[
                rest.FieldCondition(
                    key="date",
                    match=rest.MatchValue(value=del_date)
                )
            ]
        )

        # 连接 Qdrant
        client = QdrantClient(host=QDRANT_CONFIG.get("host"), port=QDRANT_CONFIG.get("port"))

        client.delete(
            collection_name=FAILED_DATA_VECTORS_COLLECTION,
            points_selector=delete_filter
        )
        logger.info(f"已删除{del_date}的数据。")


    except Exception as e:
        logger.exception(f"删除旧向量库失败: {e}")


# ========== 定时任务函数 ==========
async def run_auto_standard_jobs():
    try:
        # 1. 删除前一天的向量库
        logger.info("开始【删除向量库】")
        delete_yesterday_collection()
        logger.info("完成【删除向量库】")

        # 2. 执行品牌标准化任务
        logger.info("开始【品牌自动归一】")
        subprocess.run(["python", "auto_standard_brand.py"], check=True)
        logger.info("完成【品牌自动归一】")

        time.sleep(120)

        # 3. 执行产品标准化任务
        logger.info("开始【产品自动归一】")
        subprocess.run(["python", "auto_standard_product.py"], check=True)
        logger.info("完成【产品自动归一】")

    except subprocess.CalledProcessError as e:
        logger.error(f"定时任务执行失败: {e}")
    except Exception as e:
        logger.exception(f"定时任务异常: {e}")


# ========== 启动调度器函数 ==========
def start_scheduler_on_startup():
    """
    在 FastAPI startup 事件里调用
    """
    scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(run_auto_standard_jobs, "cron", hour=0, minute=10, misfire_grace_time=600)
    scheduler.start()
    logger.info("定时任务调度器已启动")
    return scheduler


# ========== main 入口 ==========
async def main():
    logger.info("以独立模式启动 Scheduler...")
    scheduler = start_scheduler_on_startup()

    try:
        # 阻塞运行
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler 被手动停止")
        scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
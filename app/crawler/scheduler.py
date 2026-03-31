"""
定时任务调度模块
使用 APScheduler 实现每日自动数据采集
"""

import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def crawl_daily_data():
    """每日数据采集任务"""
    from app import create_app
    from app.crawler.aqicn_crawler import AQICnCrawler, HistoricalDataGenerator
    from app.crawler.data_manager import DataManager
    from datetime import datetime, timedelta

    app = create_app()
    with app.app_context():
        logger.info("=" * 50)
        logger.info(f"定时采集任务开始: {datetime.now()}")
        logger.info("=" * 50)

        # 尝试获取实时数据
        try:
            crawler = AQICnCrawler()
            realtime_data = crawler.fetch_all_realtime()
            if realtime_data:
                import pandas as pd
                df = pd.DataFrame(realtime_data)
                manager = DataManager()
                result = manager.save_air_quality_data(df)
                logger.info(f"实时数据入库: {result}")
        except Exception as e:
            logger.error(f"获取实时数据失败: {e}")

        logger.info(f"定时采集任务完成: {datetime.now()}")


def setup_scheduler():
    """配置并启动定时任务"""
    # 每天凌晨 2:00 执行数据采集
    scheduler.add_job(
        crawl_daily_data,
        CronTrigger(hour=2, minute=0),
        id='daily_crawl',
        name='每日数据采集',
        replace_existing=True,
    )
    scheduler.start()
    logger.info("定时任务调度器已启动，每日 02:00 自动采集数据")


def stop_scheduler():
    """停止调度器"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("定时任务调度器已停止")

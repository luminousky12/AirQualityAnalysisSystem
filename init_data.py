"""
数据初始化脚本
生成 12 个城市、8 个月的历史空气质量与气象数据并导入 MySQL
用法: python init_data.py
"""

import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


def main():
    from app import create_app
    from app.crawler.aqicn_crawler import HistoricalDataGenerator, AQICnCrawler
    from app.crawler.weather_crawler import WeatherDataGenerator
    from app.crawler.data_manager import DataManager
    from app.crawler.scheduler import setup_scheduler

    app = create_app()

    with app.app_context():
        # 确认是否已有数据
        from app.models.air_quality import AirQuality
        existing = AirQuality.query.count()
        if existing > 0:
            print(f"\n数据库中已有 {existing} 条空气质量数据。")
            choice = input("是否追加新数据？(y/n): ").strip().lower()
            if choice != 'y':
                print("操作已取消。")
                return

        print("\n" + "=" * 60)
        print("  城市空气质量数据分析系统 - 数据初始化")
        print("=" * 60)

        # 1. 生成空气质量历史数据
        print("\n[1/3] 正在生成空气质量历史数据...")
        aq_gen = HistoricalDataGenerator(seed=42)
        aq_df = aq_gen.generate_all_cities('2024-06-01', '2025-03-31')
        print(f"  生成完成: {len(aq_df)} 条记录, {aq_df['city'].nunique()} 个城市")

        # 2. 生成气象历史数据
        print("\n[2/3] 正在生成气象历史数据...")
        weather_gen = WeatherDataGenerator(seed=42)
        weather_df = weather_gen.generate_all_cities('2024-06-01', '2025-03-31')
        print(f"  生成完成: {len(weather_df)} 条记录")

        # 3. 导入 MySQL
        print("\n[3/3] 正在导入数据到 MySQL...")
        manager = DataManager()

        print("  导入空气质量数据...")
        aq_result = manager.save_air_quality_data(aq_df)
        print(f"  空气质量: 插入 {aq_result['inserted']}, 跳过 {aq_result['skipped']}")

        print("  导入气象数据...")
        weather_result = manager.save_weather_data(weather_df)
        print(f"  气象数据: 插入 {weather_result['inserted']}, 跳过 {weather_result['skipped']}")

        # 统计
        stats = manager.get_data_stats()
        print("\n" + "=" * 60)
        print("  数据初始化完成！")
        print("=" * 60)
        print(f"  监测城市: {stats.get('city_count', 0)} 个")
        print(f"  空气质量数据: {stats.get('total_records', 0)} 条")
        print(f"  气象数据: {stats.get('weather_records', 0)} 条")
        print(f"  时间范围: {stats.get('date_start', '-')} ~ {stats.get('date_end', '-')}")
        print(f"\n  各城市数据量:")
        for city, count in sorted(stats.get('city_data', {}).items(), key=lambda x: -x[1]):
            print(f"    {city}: {count} 条")
        print("=" * 60)

        # 启动定时任务
        try:
            setup_scheduler()
            print("\n  定时任务已启动，每日 02:00 自动采集最新数据。")
        except Exception as e:
            print(f"\n  定时任务启动失败（不影响使用）: {e}")


if __name__ == '__main__':
    main()

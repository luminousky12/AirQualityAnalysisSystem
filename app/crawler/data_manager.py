"""
数据入库与管理模块
负责将爬取/生成的数据批量写入 MySQL，支持去重和 CSV 备份
"""

import os
import logging
from datetime import datetime

import pandas as pd
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather

logger = logging.getLogger(__name__)


class DataManager:
    """数据入库管理器"""

    def __init__(self, csv_backup_dir: str = None):
        if csv_backup_dir is None:
            csv_backup_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'data', 'raw'
            )
        self.csv_backup_dir = csv_backup_dir
        os.makedirs(csv_backup_dir, exist_ok=True)

    def save_air_quality_data(self, df: pd.DataFrame, batch_size: int = 2000) -> dict:
        """
        批量写入空气质量数据到 MySQL

        Args:
            df: 包含空气质量数据的 DataFrame
            batch_size: 每批插入的记录数

        Returns:
            dict: {'inserted': 插入数, 'skipped': 跳过数, 'total': 总数}
        """
        if df.empty:
            return {'inserted': 0, 'skipped': 0, 'total': 0}

        # CSV 备份
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_path = os.path.join(self.csv_backup_dir, f'air_quality_{timestamp}.csv')
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')
        logger.info(f"原始数据已备份到: {csv_path}")

        inserted = 0
        skipped = 0
        total = len(df)

        # 获取已存在的 (city, date, hour) 组合，用于去重
        cities = df['city'].unique().tolist()
        existing = set()
        for city in cities:
            dates = df[df['city'] == city]['date'].unique().tolist()
            rows = AirQuality.query.filter(
                AirQuality.city == city,
                AirQuality.date.in_(dates)
            ).with_entities(AirQuality.city, AirQuality.date, AirQuality.hour).all()
            existing.update(rows)

        # 构建待插入记录
        records_to_insert = []
        for _, row in df.iterrows():
            key = (row['city'], row['date'], int(row.get('hour', 0)))
            if key in existing:
                skipped += 1
                continue

            records_to_insert.append(AirQuality(
                city=row['city'],
                date=pd.to_datetime(row['date']).date(),
                hour=int(row.get('hour', 0)),
                aqi=int(row['aqi']) if pd.notna(row['aqi']) else None,
                pm25=float(row['pm25']) if pd.notna(row.get('pm25')) else None,
                pm10=float(row['pm10']) if pd.notna(row.get('pm10')) else None,
                so2=float(row['so2']) if pd.notna(row.get('so2')) else None,
                no2=float(row['no2']) if pd.notna(row.get('no2')) else None,
                co=float(row['co']) if pd.notna(row.get('co')) else None,
                o3=float(row['o3']) if pd.notna(row.get('o3')) else None,
                quality_level=row.get('quality_level'),
                primary_pollutant=row.get('primary_pollutant'),
            ))

            if len(records_to_insert) >= batch_size:
                db.session.bulk_save_objects(records_to_insert)
                db.session.commit()
                inserted += len(records_to_insert)
                logger.info(f"已插入 {inserted}/{total} 条记录...")
                records_to_insert = []

        # 插入剩余记录
        if records_to_insert:
            db.session.bulk_save_objects(records_to_insert)
            db.session.commit()
            inserted += len(records_to_insert)

        logger.info(f"数据入库完成: 插入 {inserted}, 跳过(重复) {skipped}, 总计 {total}")
        return {'inserted': inserted, 'skipped': skipped, 'total': total}

    def save_weather_data(self, df: pd.DataFrame, batch_size: int = 2000) -> dict:
        """批量写入气象数据"""
        if df.empty:
            return {'inserted': 0, 'skipped': 0, 'total': 0}

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_path = os.path.join(self.csv_backup_dir, f'weather_{timestamp}.csv')
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')
        logger.info(f"气象数据已备份到: {csv_path}")

        inserted = 0
        skipped = 0
        total = len(df)

        cities = df['city'].unique().tolist()
        existing = set()
        for city in cities:
            dates = df[df['city'] == city]['date'].unique().tolist()
            rows = Weather.query.filter(
                Weather.city == city,
                Weather.date.in_(dates)
            ).with_entities(Weather.city, Weather.date).all()
            existing.update(rows)

        records_to_insert = []
        for _, row in df.iterrows():
            key = (row['city'], row['date'])
            if key in existing:
                skipped += 1
                continue

            records_to_insert.append(Weather(
                city=row['city'],
                date=pd.to_datetime(row['date']).date(),
                temperature=float(row['temperature']) if pd.notna(row.get('temperature')) else None,
                humidity=float(row['humidity']) if pd.notna(row.get('humidity')) else None,
                wind_speed=float(row['wind_speed']) if pd.notna(row.get('wind_speed')) else None,
                wind_direction=row.get('wind_direction'),
                weather_type=row.get('weather_type'),
                precipitation=float(row['precipitation']) if pd.notna(row.get('precipitation')) else None,
                pressure=float(row['pressure']) if pd.notna(row.get('pressure')) else None,
            ))

            if len(records_to_insert) >= batch_size:
                db.session.bulk_save_objects(records_to_insert)
                db.session.commit()
                inserted += len(records_to_insert)
                logger.info(f"已插入 {inserted}/{total} 条气象记录...")
                records_to_insert = []

        if records_to_insert:
            db.session.bulk_save_objects(records_to_insert)
            db.session.commit()
            inserted += len(records_to_insert)

        logger.info(f"气象数据入库完成: 插入 {inserted}, 跳过 {skipped}, 总计 {total}")
        return {'inserted': inserted, 'skipped': skipped, 'total': total}

    def get_data_stats(self) -> dict:
        """获取数据统计信息"""
        try:
            total_records = AirQuality.query.count()
            city_count = AirQuality.query.distinct(AirQuality.city).count()

            # 获取日期范围
            date_range = db.session.query(
                db.func.min(AirQuality.date),
                db.func.max(AirQuality.date)
            ).first()

            # 各城市数据量
            city_data = db.session.query(
                AirQuality.city,
                db.func.count(AirQuality.id)
            ).group_by(AirQuality.city).all()

            weather_count = Weather.query.count()

            return {
                'total_records': total_records,
                'city_count': city_count,
                'date_start': str(date_range[0]) if date_range[0] else None,
                'date_end': str(date_range[1]) if date_range[1] else None,
                'city_data': {city: count for city, count in city_data},
                'weather_records': weather_count,
            }
        except Exception as e:
            logger.error(f"获取数据统计失败: {e}")
            return {}

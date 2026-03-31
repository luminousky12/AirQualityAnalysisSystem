"""
数据清洗模块
去重、统一格式、标准化数据类型
"""

import logging
import pandas as pd
import numpy as np
from app.extensions import db
from app.models.air_quality import AirQuality

logger = logging.getLogger(__name__)


class DataCleaner:
    """数据清洗器"""

    def __init__(self):
        self.pollutant_cols = ['aqi', 'pm25', 'pm10', 'so2', 'no2', 'co', 'o3']
        self.cleaned_count = 0

    def load_data(self, city: str = None, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """从 MySQL 加载数据"""
        query = db.session.query(AirQuality)
        if city:
            query = query.filter(AirQuality.city == city)
        if start_date:
            query = query.filter(AirQuality.date >= start_date)
        if end_date:
            query = query.filter(AirQuality.date <= end_date)
        query = query.order_by(AirQuality.city, AirQuality.date, AirQuality.hour)
        df = pd.read_sql(query.statement, db.engine)
        return df

    def remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        去除重复记录（基于 city + date + hour）

        Returns:
            (cleaned_df, removed_count)
        """
        before = len(df)
        key_cols = ['city', 'date']
        if 'hour' in df.columns:
            key_cols.append('hour')

        df_clean = df.drop_duplicates(subset=key_cols, keep='first')
        removed = before - len(df_clean)
        self.cleaned_count += removed

        if removed > 0:
            logger.info(f"去重: 移除了 {removed} 条重复记录")
        return df_clean

    def standardize_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化数据类型"""
        # 确保 date 是 datetime 类型
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])

        # 确保数值列为 float
        for col in self.pollutant_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')

        # 确保字符串列
        if 'city' in df.columns:
            df['city'] = df['city'].str.strip()
        if 'quality_level' in df.columns:
            df['quality_level'] = df['quality_level'].str.strip() if df['quality_level'].dtype == object else df['quality_level']
        if 'primary_pollutant' in df.columns:
            df['primary_pollutant'] = df['primary_pollutant'].str.strip() if df['primary_pollutant'].dtype == object else df['primary_pollutant']

        logger.info("数据类型标准化完成")
        return df

    def validate_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        验证数值合理性，将明显不合理的值设为 NaN

        合理范围基于国标:
        - AQI: 0-500
        - PM2.5: 0-500 μg/m³
        - PM10: 0-600 μg/m³
        - SO2: 0-150 μg/m³
        - NO2: 0-200 μg/m³
        - CO: 0-50 mg/m³
        - O3: 0-300 μg/m³
        """
        ranges = {
            'aqi': (0, 500), 'pm25': (0, 500), 'pm10': (0, 600),
            'so2': (0, 150), 'no2': (0, 200), 'co': (0, 50), 'o3': (0, 300),
        }

        invalidated = 0
        for col, (lo, hi) in ranges.items():
            if col not in df.columns:
                continue
            mask = (df[col] < lo) | (df[col] > hi)
            count = mask.sum()
            if count > 0:
                invalidated += count
                df.loc[mask, col] = np.nan
                logger.info(f"  {col}: {count} 个值超出合理范围 [{lo}, {hi}]，已标记为 NaN")

        self.cleaned_count += invalidated
        logger.info(f"值验证完成: {invalidated} 个不合理值被标记")
        return df

    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        执行完整清洗流程

        Args:
            df: 原始 DataFrame

        Returns:
            清洗后的 DataFrame
        """
        self.cleaned_count = 0
        logger.info(f"开始数据清洗，共 {len(df)} 条记录")

        df = self.standardize_types(df)
        df = self.remove_duplicates(df)
        df = self.validate_values(df)

        logger.info(f"数据清洗完成: 处理了 {self.cleaned_count} 条异常，剩余 {len(df)} 条")
        return df

    def save_cleaned_data(self, df: pd.DataFrame) -> int:
        """
        将清洗后的数据写回 MySQL（更新已有记录）

        Returns:
            更新的记录数
        """
        updated = 0
        batch_size = 500

        for i in range(0, len(df), batch_size):
            batch = df.iloc[i:i + batch_size]
            for _, row in batch.iterrows():
                record = db.session.query(AirQuality).filter(
                    AirQuality.city == row['city'],
                    AirQuality.date == pd.to_datetime(row['date']).date(),
                    AirQuality.hour == int(row.get('hour', 0))
                ).first()

                if record:
                    for col in self.pollutant_cols:
                        if col in row.index and pd.notna(row[col]):
                            setattr(record, col, float(row[col]))

                    # 重新计算污染等级
                    if pd.notna(row.get('aqi')):
                        from app.preprocessing.cleaner import get_aqi_level
                        record.quality_level = get_aqi_level(int(row['aqi']))

            db.session.commit()
            updated += len(batch)

        logger.info(f"清洗后数据已写回: 更新 {updated} 条记录")
        return updated


def get_aqi_level(aqi: int) -> str:
    """根据 AQI 值判断空气质量等级（GB 3095-2012）"""
    if aqi <= 50:
        return '优'
    elif aqi <= 100:
        return '良'
    elif aqi <= 150:
        return '轻度污染'
    elif aqi <= 200:
        return '中度污染'
    elif aqi <= 300:
        return '重度污染'
    else:
        return '严重污染'

"""
数据质量评估模块
统计各城市各指标的缺失率、异常值比例，生成数据质量报告
"""

import logging
import pandas as pd
import numpy as np
from sqlalchemy import text
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather

logger = logging.getLogger(__name__)

# 各指标的合理范围（基于国标 GB 3095-2012）
INDICATOR_RANGES = {
    'aqi': (0, 500),
    'pm25': (0, 500),
    'pm10': (0, 600),
    'so2': (0, 150),
    'no2': (0, 200),
    'co': (0, 50),
    'o3': (0, 300),
}


class DataQualityAssessor:
    """数据质量评估器"""

    def __init__(self):
        self.pollutant_cols = ['aqi', 'pm25', 'pm10', 'so2', 'no2', 'co', 'o3']

    def load_air_quality_data(self, city: str = None, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """从 MySQL 加载空气质量数据到 DataFrame"""
        query = db.session.query(AirQuality)
        if city:
            query = query.filter(AirQuality.city == city)
        if start_date:
            query = query.filter(AirQuality.date >= start_date)
        if end_date:
            query = query.filter(AirQuality.date <= end_date)
        query = query.order_by(AirQuality.city, AirQuality.date, AirQuality.hour)

        df = pd.read_sql(query.statement, db.engine)
        logger.info(f"加载了 {len(df)} 条空气质量数据")
        return df

    def load_weather_data(self, city: str = None) -> pd.DataFrame:
        """从 MySQL 加载气象数据"""
        query = db.session.query(Weather)
        if city:
            query = query.filter(Weather.city == city)
        df = pd.read_sql(query.statement, db.engine)
        logger.info(f"加载了 {len(df)} 条气象数据")
        return df

    def assess_missing(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        评估各指标的缺失情况

        Returns:
            DataFrame: 各指标缺失统计
        """
        total = len(df)
        if total == 0:
            return pd.DataFrame()

        stats = []
        for col in self.pollutant_cols:
            if col in df.columns:
                missing = df[col].isna().sum()
                missing_rate = missing / total * 100
                stats.append({
                    '指标': col.upper(),
                    '总记录数': total,
                    '缺失数': int(missing),
                    '缺失率(%)': round(missing_rate, 2),
                    '有效率(%)': round(100 - missing_rate, 2),
                })

        result = pd.DataFrame(stats)
        logger.info(f"缺失率评估完成: {len(result)} 个指标")
        return result

    def assess_missing_by_city(self, df: pd.DataFrame) -> pd.DataFrame:
        """按城市评估缺失率"""
        if df.empty:
            return pd.DataFrame()

        results = []
        for city in df['city'].unique():
            city_df = df[df['city'] == city]
            row = {'城市': city, '总记录数': len(city_df)}
            for col in self.pollutant_cols:
                if col in city_df.columns:
                    row[f'{col}_缺失率(%)'] = round(city_df[col].isna().mean() * 100, 2)
            results.append(row)

        return pd.DataFrame(results)

    def detect_outliers_iqr(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        使用 IQR 方法检测异常值

        Returns:
            DataFrame: 各指标异常值统计
        """
        stats = []
        for col in self.pollutant_cols:
            if col not in df.columns:
                continue
            series = df[col].dropna()
            if len(series) == 0:
                continue

            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr

            outlier_count = ((series < lower) | (series > upper)).sum()
            outlier_rate = outlier_count / len(series) * 100

            # 同时检查是否超出国标范围
            range_low, range_high = INDICATOR_RANGES.get(col, (None, None))
            out_of_range = 0
            if range_low is not None and range_high is not None:
                out_of_range = ((series < range_low) | (series > range_high)).sum()

            stats.append({
                '指标': col.upper(),
                'Q1': round(q1, 2),
                'Q3': round(q3, 2),
                'IQR': round(iqr, 2),
                '下界': round(lower, 2),
                '上界': round(upper, 2),
                '异常值数(IQR)': int(outlier_count),
                '异常率(IQR)(%)': round(outlier_rate, 2),
                '超出国标数': int(out_of_range),
            })

        return pd.DataFrame(stats)

    def detect_duplicates(self, df: pd.DataFrame) -> dict:
        """检测重复记录"""
        if 'city' in df.columns and 'date' in df.columns:
            key_cols = ['city', 'date']
            if 'hour' in df.columns:
                key_cols.append('hour')
            dup_count = df.duplicated(subset=key_cols, keep=False).sum()
            return {
                '重复记录数': int(dup_count),
                '重复率(%)': round(dup_count / len(df) * 100, 4) if len(df) > 0 else 0,
            }
        return {'重复记录数': 0, '重复率(%)': 0}

    def generate_report(self, city: str = None) -> dict:
        """
        生成完整的数据质量报告

        Returns:
            dict: 包含各维度评估结果
        """
        logger.info(f"开始生成数据质量报告{' (城市: ' + city + ')' if city else ''}...")

        df = self.load_air_quality_data(city=city)

        if df.empty:
            return {'error': '没有找到数据', 'total_records': 0}

        report = {
            '总记录数': len(df),
            '城市数': df['city'].nunique(),
            '日期范围': f"{df['date'].min()} ~ {df['date'].max()}",
            '各指标缺失率': self.assess_missing(df).to_dict('records'),
            '各城市缺失率': self.assess_missing_by_city(df).to_dict('records'),
            '异常值检测': self.detect_outliers_iqr(df).to_dict('records'),
            '重复记录': self.detect_duplicates(df),
        }

        # 整体评分
        missing_stats = report['各指标缺失率']
        if missing_stats:
            avg_missing = sum(r['缺失率(%)'] for r in missing_stats) / len(missing_stats)
            outlier_stats = report['异常值检测']
            avg_outlier = sum(r['异常率(IQR)(%)'] for r in outlier_stats) / len(outlier_stats) if outlier_stats else 0
            score = max(0, min(100, 100 - avg_missing - avg_outlier * 0.5))
            report['数据质量评分'] = round(score, 1)

        logger.info(f"数据质量报告生成完成，评分: {report.get('数据质量评分', 'N/A')}")
        return report

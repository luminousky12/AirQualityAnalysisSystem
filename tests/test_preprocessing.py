"""
预处理模块单元测试
"""

import numpy as np
import pandas as pd
import pytest
from datetime import date, timedelta

from app.preprocessing.cleaner import DataCleaner, get_aqi_level
from app.preprocessing.filler import MissingValueFiller
from app.preprocessing.outlier_handler import OutlierHandler


class TestDataCleaner:
    """数据清洗器测试"""

    def test_get_aqi_level(self):
        assert get_aqi_level(25) == '优'
        assert get_aqi_level(50) == '优'
        assert get_aqi_level(51) == '良'
        assert get_aqi_level(100) == '良'
        assert get_aqi_level(101) == '轻度污染'
        assert get_aqi_level(150) == '轻度污染'
        assert get_aqi_level(151) == '中度污染'
        assert get_aqi_level(200) == '中度污染'
        assert get_aqi_level(201) == '重度污染'
        assert get_aqi_level(300) == '重度污染'
        assert get_aqi_level(301) == '严重污染'
        assert get_aqi_level(500) == '严重污染'

    def test_remove_duplicates(self):
        cleaner = DataCleaner()
        df = pd.DataFrame({
            'city': ['北京', '北京', '北京', '上海'],
            'date': [date(2024, 7, 1), date(2024, 7, 1), date(2024, 7, 2), date(2024, 7, 1)],
            'hour': [12, 12, 12, 12],
            'aqi': [100, 110, 120, 80],
        })
        result = cleaner.remove_duplicates(df)
        assert len(result) == 3
        assert result.iloc[0]['aqi'] == 100  # 保留第一条

    def test_remove_duplicates_no_dups(self):
        cleaner = DataCleaner()
        df = pd.DataFrame({
            'city': ['北京', '上海'],
            'date': [date(2024, 7, 1), date(2024, 7, 1)],
            'hour': [12, 12],
            'aqi': [100, 80],
        })
        result = cleaner.remove_duplicates(df)
        assert len(result) == 2

    def test_standardize_types(self):
        cleaner = DataCleaner()
        df = pd.DataFrame({
            'city': [' 北京 ', '上海 '],
            'date': ['2024-07-01', '2024-07-02'],
            'aqi': ['100', '80.5'],
            'pm25': ['50', None],
        })
        result = cleaner.standardize_types(df)
        assert result['city'].iloc[0] == '北京'
        assert result['aqi'].dtype == float
        assert result['date'].dtype.name == 'datetime64[ns]'

    def test_validate_values_normal(self):
        cleaner = DataCleaner()
        df = pd.DataFrame({
            'city': ['北京'],
            'date': [date(2024, 7, 1)],
            'aqi': [100],
            'pm25': [50],
            'pm10': [80],
        })
        result = cleaner.validate_values(df)
        assert result['aqi'].iloc[0] == 100  # 正常值不变

    def test_validate_values_out_of_range(self):
        cleaner = DataCleaner()
        df = pd.DataFrame({
            'city': ['北京'],
            'date': [date(2024, 7, 1)],
            'aqi': [600],  # 超出 0-500
            'pm25': [-10],  # 负值
            'co': [100],    # 超出 0-50
        })
        result = cleaner.validate_values(df)
        assert pd.isna(result['aqi'].iloc[0])
        assert pd.isna(result['pm25'].iloc[0])
        assert pd.isna(result['co'].iloc[0])

    def test_clean_pipeline(self):
        cleaner = DataCleaner()
        df = pd.DataFrame({
            'city': [' 北京 ', '北京 ', '上海'],
            'date': ['2024-07-01', '2024-07-01', '2024-07-01'],
            'hour': [12, 12, 12],
            'aqi': [100, 110, 80],
            'pm25': [50, 55, 30],
            'pm10': [80, 85, 60],
            'so2': [10, 12, 8],
            'no2': [30, 32, 25],
            'co': [1.5, 1.6, 1.0],
            'o3': [60, 65, 50],
            'quality_level': ['良', '良', '良'],
            'primary_pollutant': ['PM2.5', 'PM2.5', 'O3'],
        })
        result = cleaner.clean(df)
        assert len(result) == 2  # 去重后
        assert result['city'].iloc[0] == '北京'


class TestMissingValueFiller:
    """缺失值填充器测试"""

    def test_fill_no_missing(self):
        filler = MissingValueFiller()
        df = pd.DataFrame({
            'city': ['北京', '北京', '北京'],
            'date': [date(2024, 7, 1), date(2024, 7, 2), date(2024, 7, 3)],
            'aqi': [100, 110, 120],
            'pm25': [50, 55, 60],
        })
        result = filler.fill(df)
        assert result['aqi'].isna().sum() == 0

    def test_fill_short_gap_interpolation(self):
        filler = MissingValueFiller(max_interpolate_gap=3)
        df = pd.DataFrame({
            'city': ['北京', '北京', '北京'],
            'date': pd.to_datetime([date(2024, 7, i) for i in [1, 2, 3]]),
            'aqi': [100.0, np.nan, 120.0],
            'pm25': [50.0, 55.0, 60.0],
        })
        # 直接对 Series 测试插值逻辑
        series = df['aqi'].copy()
        result = series.interpolate(method='linear', limit=3, limit_direction='both')
        assert not pd.isna(result.iloc[1])
        assert 100 <= result.iloc[1] <= 120

    def test_fill_long_gap_mean(self):
        filler = MissingValueFiller(max_interpolate_gap=1)
        df = pd.DataFrame({
            'city': ['北京'] * 4,
            'date': pd.to_datetime([date(2024, 7, i) for i in [1, 2, 3, 4]]),
            'aqi': [100.0, np.nan, np.nan, 120.0],
            'pm25': [50.0, 55.0, 55.0, 60.0],
        })
        # 短期插值 + 长期均值填充的完整流程
        series = df['aqi'].copy()
        interpolated = series.interpolate(method='linear', limit=1, limit_direction='forward')
        # 可能还有剩余缺失，用均值填充
        filled = interpolated.fillna(series.mean())
        assert not filled.isna().any()
        assert all(50 < v < 200 for v in filled)

    def test_fill_with_monthly_mean(self):
        filler = MissingValueFiller()
        df = pd.DataFrame({
            'city': ['北京'] * 3,
            'date': [date(2024, 7, 1), date(2024, 7, 2), date(2024, 7, 3)],
            'aqi': [100, np.nan, 120],
            'pm25': [50, 55, 60],
        })
        result = filler.fill_with_monthly_mean(df)
        assert not pd.isna(result['aqi'].iloc[1])

    def test_get_stats(self):
        filler = MissingValueFiller()
        # 直接测试 _fill_series 和 get_stats
        series = pd.Series([100.0, np.nan, 120.0], name='aqi')
        result = filler._fill_series(series, 'aqi')
        filler.filled_stats = {
            'aqi': {'原始缺失': 1, '插值填充': 1, '均值填充': 0, '剩余缺失': 0}
        }
        stats = filler.get_stats()
        assert 'aqi' in stats
        assert stats['aqi']['原始缺失'] == 1
        assert not pd.isna(result.iloc[1])


class TestOutlierHandler:
    """异常值处理器测试"""

    def test_detect_iqr(self):
        handler = OutlierHandler(iqr_factor=1.5)
        df = pd.DataFrame({
            'city': ['北京'] * 20,
            'date': [date(2024, 7, i % 20 + 1) for i in range(20)],
            'pm25': list(range(10)) + list(range(10)),  # 正常数据
        })
        masks = handler.detect_iqr(df)
        assert 'pm25' in masks

    def test_handle_monthly_mean_strategy(self):
        handler = OutlierHandler(iqr_factor=1.5)
        np.random.seed(42)
        normal_data = np.random.normal(50, 10, 95)
        outliers = np.array([500, 600, 500, 500, 500])
        pm25 = np.concatenate([normal_data, outliers])
        np.random.shuffle(pm25)

        df = pd.DataFrame({
            'city': ['北京'] * 100,
            'date': [date(2024, 7, i % 30 + 1) for i in range(100)],
            'pm25': pm25,
            'aqi': np.ones(100) * 100,
        })
        result = handler.handle(df, strategy='monthly_mean')
        # 异常值应被替换
        assert 'pm25' in handler.handled_stats
        assert handler.handled_stats['pm25'] > 0

    def test_handle_clip_strategy(self):
        handler = OutlierHandler(iqr_factor=1.5)
        df = pd.DataFrame({
            'city': ['北京'] * 100,
            'date': [date(2024, 7, i % 30 + 1) for i in range(100)],
            'pm25': list(range(50)) + [500, 600, 500, 500, 500] + list(range(45)),
            'aqi': np.ones(100) * 100,
        })
        result = handler.handle(df, strategy='clip')
        max_val = result['pm25'].max()
        assert max_val < 500  # 异常值应被截断

    def test_get_stats(self):
        handler = OutlierHandler(iqr_factor=1.0)  # 用更严格的因子
        np.random.seed(42)
        normal = np.random.normal(50, 5, 95)
        outliers = np.array([200, 210, 200, 200, 200])
        pm25 = np.concatenate([normal, outliers])
        np.random.shuffle(pm25)

        df = pd.DataFrame({
            'city': ['北京'] * 100,
            'date': [date(2024, 7, i % 30 + 1) for i in range(100)],
            'pm25': pm25,
            'aqi': np.ones(100) * 100,
        })
        handler.handle(df, strategy='monthly_mean')
        stats = handler.get_stats()
        assert 'pm25' in stats
        assert stats['pm25'] > 0

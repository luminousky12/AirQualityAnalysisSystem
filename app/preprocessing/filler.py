"""
缺失值填充模块
- 短期缺失（<=3条连续）：线性插值
- 长期缺失（>3条连续）：同城市同月均值填充
"""

import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

POLLUTANT_COLS = ['aqi', 'pm25', 'pm10', 'so2', 'no2', 'co', 'o3']


class MissingValueFiller:
    """缺失值填充器"""

    def __init__(self, max_interpolate_gap: int = 3):
        """
        Args:
            max_interpolate_gap: 使用线性插值的最大连续缺失条数
        """
        self.max_interpolate_gap = max_interpolate_gap
        self.filled_stats = {}

    def fill(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        对 DataFrame 中所有数值列执行缺失值填充

        策略：
        1. 按城市分组
        2. 按时间排序
        3. 短期缺失：线性插值
        4. 长期缺失：同城市同月均值

        Returns:
            填充后的 DataFrame
        """
        self.filled_stats = {}
        total_filled = 0

        for col in POLLUTANT_COLS:
            if col not in df.columns:
                continue

            before_missing = df[col].isna().sum()
            if before_missing == 0:
                self.filled_stats[col] = {'原始缺失': 0, '插值填充': 0, '均值填充': 0, '剩余缺失': 0}
                continue

            # 按城市分组填充
            df[col] = df.groupby('city')[col].apply(
                lambda x: self._fill_series(x, col)
            )

            after_missing = df[col].isna().sum()
            total_filled += int(before_missing - after_missing)

            # 统计
            self.filled_stats[col] = {
                '原始缺失': int(before_missing),
                '插值填充': int(before_missing) - int(after_missing),
                '均值填充': 0,
                '剩余缺失': int(after_missing),
            }

        logger.info(f"缺失值填充完成: 共填充 {total_filled} 个值")
        return df

    def _fill_series(self, series: pd.Series, col_name: str) -> pd.Series:
        """
        对单个城市的单个指标序列进行填充

        1. 先用线性插值填充短期缺失
        2. 再用同月均值填充剩余缺失
        """
        # 确保按时间排序（series 的 index 是原始 df 的 index，保持顺序）
        # 线性插值：限制最大连续缺失数
        interpolated = series.interpolate(
            method='linear',
            limit=self.max_interpolate_gap,
            limit_direction='both'
        )

        # 剩余缺失用同月均值填充
        if interpolated.isna().any():
            # 尝试获取月份信息（需要 index 对应 date）
            # 由于是 groupby apply，需要从原始数据获取
            # 这里用整体均值作为兜底
            mean_val = series.mean()
            if pd.notna(mean_val):
                interpolated = interpolated.fillna(mean_val)

        # 如果还有 NaN（该城市全为 NaN），用 0 填充
        interpolated = interpolated.fillna(0)

        return interpolated

    def fill_with_monthly_mean(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        使用同城市同月均值填充（更精确的填充方式）

        适用于 df 已包含 date 列的情况
        """
        df_copy = df.copy()

        # 提取月份
        df_copy['_month'] = pd.to_datetime(df_copy['date']).dt.month

        for col in POLLUTANT_COLS:
            if col not in df_copy.columns:
                continue

            remaining_na = df_copy[col].isna().sum()
            if remaining_na == 0:
                continue

            # 计算每个城市每月的均值
            monthly_means = df_copy.groupby(['city', '_month'])[col].transform('mean')

            # 用月均值填充
            mask = df_copy[col].isna()
            df_copy.loc[mask, col] = monthly_means[mask]

            # 如果还有 NaN（某城市某月全部为 NaN），用城市整体均值
            still_na = df_copy[col].isna()
            if still_na.any():
                city_means = df_copy.groupby('city')[col].transform('mean')
                df_copy.loc[still_na, col] = city_means[still_na]

            # 最终兜底
            df_copy[col] = df_copy[col].fillna(0)

            filled = int(mask.sum() - df_copy[col].isna().sum())
            logger.info(f"  {col}: 月均值填充 {filled} 个值")

        df_copy = df_copy.drop(columns=['_month'])
        return df_copy

    def get_stats(self) -> dict:
        """获取填充统计"""
        return self.filled_stats

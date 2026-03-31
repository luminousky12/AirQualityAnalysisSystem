"""
异常值处理模块
- IQR 方法检测异常值
- 超出国标范围的值替换
- 替换策略：同城市同月均值
"""

import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

POLLUTANT_COLS = ['pm25', 'pm10', 'so2', 'no2', 'co', 'o3']

# 各指标的国标浓度限值（用于异常值检测参考）
# 基于 GB 3095-2012 二级标准
NATIONAL_STANDARDS = {
    'pm25': {'annual': 35, 'daily_24h': 75},
    'pm10': {'annual': 70, 'daily_24h': 150},
    'so2': {'annual': 60, 'daily_24h': 150},
    'no2': {'annual': 40, 'daily_24h': 80},
    'co': {'daily_24h': 4},  # mg/m³
    'o3': {'daily_8h': 160},
}


class OutlierHandler:
    """异常值处理器"""

    def __init__(self, iqr_factor: float = 1.5):
        """
        Args:
            iqr_factor: IQR 倍数因子，默认 1.5
        """
        self.iqr_factor = iqr_factor
        self.handled_stats = {}

    def detect_iqr(self, df: pd.DataFrame) -> dict:
        """
        使用 IQR 方法检测异常值，返回异常值的 mask

        Returns:
            dict: {col: boolean_mask}
        """
        masks = {}
        for col in POLLUTANT_COLS:
            if col not in df.columns:
                continue
            series = df[col].dropna()
            if len(series) < 4:
                masks[col] = pd.Series(False, index=df.index)
                continue

            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            iqr = q3 - q1
            lower = q1 - self.iqr_factor * iqr
            upper = q3 + self.iqr_factor * iqr

            mask = (df[col] < lower) | (df[col] > upper)
            masks[col] = mask

        return masks

    def handle(self, df: pd.DataFrame, strategy: str = 'monthly_mean') -> pd.DataFrame:
        """
        处理异常值

        策略:
        - 'monthly_mean': 替换为同城市同月均值（默认）
        - 'clip': 截断到 IQR 上下界
        - 'remove': 删除含异常值的行

        Args:
            df: 数据 DataFrame
            strategy: 处理策略

        Returns:
            处理后的 DataFrame
        """
        self.handled_stats = {}

        # 提取月份
        df_copy = df.copy()
        df_copy['_month'] = pd.to_datetime(df_copy['date']).dt.month

        for col in POLLUTANT_COLS:
            if col not in df_copy.columns:
                continue

            # 检测异常值
            series = df_copy[col].dropna()
            if len(series) < 4:
                self.handled_stats[col] = 0
                continue

            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            iqr = q3 - q1
            lower = q1 - self.iqr_factor * iqr
            upper = q3 + self.iqr_factor * iqr

            outlier_mask = (df_copy[col] < lower) | (df_copy[col] > upper)
            outlier_count = outlier_mask.sum()

            if outlier_count == 0:
                self.handled_stats[col] = 0
                continue

            if strategy == 'monthly_mean':
                # 用同城市同月的中位数替换（中位数比均值更抗异常值影响）
                monthly_median = df_copy.groupby(['city', '_month'])[col].transform('median')
                df_copy.loc[outlier_mask, col] = monthly_median[outlier_mask]

                # 如果替换后还有 NaN，用城市整体中位数
                still_na = df_copy.loc[outlier_mask, col].isna()
                if still_na.any():
                    city_median = df_copy.groupby('city')[col].transform('median')
                    df_copy.loc[outlier_mask, col] = np.where(
                        still_na, city_median[outlier_mask], df_copy.loc[outlier_mask, col]
                    )

            elif strategy == 'clip':
                df_copy[col] = df_copy[col].clip(lower=lower, upper=upper)

            elif strategy == 'remove':
                df_copy = df_copy[~outlier_mask]

            self.handled_stats[col] = int(outlier_count)
            logger.info(f"  {col}: 处理了 {outlier_count} 个异常值 (策略: {strategy})")

        # 移除临时列
        if '_month' in df_copy.columns:
            df_copy = df_copy.drop(columns=['_month'])

        total = sum(self.handled_stats.values())
        logger.info(f"异常值处理完成: 共处理 {total} 个异常值")
        return df_copy

    def get_stats(self) -> dict:
        """获取处理统计"""
        return self.handled_stats

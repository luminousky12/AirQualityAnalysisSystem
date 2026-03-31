"""
预处理流水线
串联: 数据加载 → 清洗 → 缺失值填充 → 异常值处理 → AQI 等级重新划分 → 结果写回
"""

import logging
import os
import pandas as pd
from datetime import datetime

from app.extensions import db
from app.models.air_quality import AirQuality
from app.preprocessing.quality_report import DataQualityAssessor
from app.preprocessing.cleaner import DataCleaner, get_aqi_level
from app.preprocessing.filler import MissingValueFiller
from app.preprocessing.outlier_handler import OutlierHandler

logger = logging.getLogger(__name__)

POLLUTANT_COLS = ['aqi', 'pm25', 'pm10', 'so2', 'no2', 'co', 'o3']


class PreprocessingPipeline:
    """数据预处理流水线"""

    def __init__(self):
        self.assessor = DataQualityAssessor()
        self.cleaner = DataCleaner()
        self.filler = MissingValueFiller(max_interpolate_gap=3)
        self.outlier_handler = OutlierHandler(iqr_factor=1.5)
        self.report = {}

    def run(self, city: str = None, start_date: str = None, end_date: str = None,
            dry_run: bool = False) -> dict:
        """
        执行完整预处理流水线

        Args:
            city: 指定城市（None 表示全部城市）
            start_date: 开始日期
            end_date: 结束日期
            dry_run: 试运行模式（不写回数据库）

        Returns:
            dict: 预处理报告
        """
        mode = "试运行" if dry_run else "正式执行"
        logger.info(f"{'='*60}")
        logger.info(f"预处理流水线启动 [{mode}]")
        logger.info(f"{'='*60}")

        # ── Step 1: 加载数据 ──
        logger.info("[Step 1/6] 加载数据...")
        df = self.cleaner.load_data(city=city, start_date=start_date, end_date=end_date)
        if df.empty:
            logger.warning("没有找到数据")
            return {'error': '没有找到数据'}

        original_count = len(df)
        self.report['原始记录数'] = original_count
        self.report['城市数'] = df['city'].nunique()

        # ── Step 2: 预处理前质量评估 ──
        logger.info("[Step 2/6] 预处理前数据质量评估...")
        before_report = self.assessor.generate_report(city=city)
        self.report['预处理前质量'] = before_report

        # ── Step 3: 数据清洗 ──
        logger.info("[Step 3/6] 数据清洗（去重 + 格式化 + 值验证）...")
        df = self.cleaner.clean(df)
        after_clean = len(df)
        self.report['清洗后记录数'] = after_clean
        self.report['清洗移除数'] = original_count - after_clean

        # ── Step 4: 缺失值填充 ──
        logger.info("[Step 4/6] 缺失值填充...")
        df = self.filler.fill(df)
        # 额外用月均值填充
        df = self.filler.fill_with_monthly_mean(df)
        self.report['缺失值填充统计'] = self.filler.get_stats()

        # 统计各列缺失率
        missing_after = {}
        for col in POLLUTANT_COLS:
            if col in df.columns:
                missing_after[col] = int(df[col].isna().sum())
        self.report['填充后剩余缺失'] = missing_after

        # ── Step 5: 异常值处理 ──
        logger.info("[Step 5/6] 异常值处理...")
        df = self.outlier_handler.handle(df, strategy='monthly_mean')
        self.report['异常值处理统计'] = self.outlier_handler.get_stats()

        # ── Step 6: 重新计算 AQI 等级 ──
        logger.info("[Step 6/6] 重新计算 AQI 等级...")
        self._recalculate_levels(df)
        self.report['最终记录数'] = len(df)

        # ── 写回数据库 ──
        if not dry_run:
            logger.info("写回数据库...")
            updated = self._save_to_db(df)
            self.report['数据库更新数'] = updated
        else:
            self.report['数据库更新数'] = 0
            logger.info("试运行模式，跳过数据库写入")

        # ── 预处理后质量评估 ──
        logger.info("生成预处理后质量评估...")
        # 用当前 df 评估
        after_quality = self._quick_assess(df)
        self.report['预处理后质量'] = after_quality

        logger.info(f"{'='*60}")
        logger.info(f"预处理流水线完成")
        logger.info(f"  原始: {original_count} → 清洗后: {after_clean} → 最终: {len(df)}")
        logger.info(f"  数据质量评分: {before_report.get('数据质量评分', 'N/A')} → {after_quality.get('评分', 'N/A')}")
        logger.info(f"{'='*60}")

        return self.report

    def _recalculate_levels(self, df: pd.DataFrame):
        """重新计算 AQI 污染等级和首要污染物"""
        if 'aqi' not in df.columns:
            return

        # 等级
        df['quality_level'] = df['aqi'].apply(lambda x: get_aqi_level(int(x)) if pd.notna(x) else None)

        # 首要污染物
        def get_primary(row):
            if pd.isna(row.get('aqi')) or row.get('aqi', 0) <= 50:
                return '-'
            pollutants = {
                'PM2.5': row.get('pm25', 0) or 0,
                'PM10': row.get('pm10', 0) or 0,
                'O3': row.get('o3', 0) or 0,
                'NO2': row.get('no2', 0) or 0,
                'SO2': row.get('so2', 0) or 0,
            }
            return max(pollutants, key=pollutants.get)

        if all(c in df.columns for c in ['pm25', 'pm10', 'o3', 'no2']):
            df['primary_pollutant'] = df.apply(get_primary, axis=1)

        logger.info("AQI 等级和首要污染物已重新计算")

    def _save_to_db(self, df: pd.DataFrame) -> int:
        """将预处理后的数据写回 MySQL"""
        updated = 0
        batch_size = 500

        for i in range(0, len(df), batch_size):
            batch = df.iloc[i:i + batch_size]
            for _, row in batch.iterrows():
                try:
                    record = db.session.query(AirQuality).filter(
                        AirQuality.city == row['city'],
                        AirQuality.date == pd.to_datetime(row['date']).date(),
                        AirQuality.hour == int(row.get('hour', 0))
                    ).first()

                    if record:
                        for col in POLLUTANT_COLS:
                            if col in row.index and pd.notna(row[col]):
                                setattr(record, col, float(row[col]))
                        if pd.notna(row.get('quality_level')):
                            record.quality_level = row['quality_level']
                        if pd.notna(row.get('primary_pollutant')):
                            record.primary_pollutant = row['primary_pollutant']
                except Exception as e:
                    logger.error(f"更新记录失败: {e}")
                    continue

            try:
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                logger.error(f"批量提交失败: {e}")

            updated += len(batch)

        logger.info(f"数据写回完成: {updated} 条记录")
        return updated

    def _quick_assess(self, df: pd.DataFrame) -> dict:
        """快速评估 DataFrame 的数据质量"""
        if df.empty:
            return {'评分': 0}

        total = len(df)
        missing_total = 0
        for col in POLLUTANT_COLS:
            if col in df.columns:
                missing_total += df[col].isna().sum()

        avg_missing_rate = missing_total / (total * len(POLLUTANT_COLS)) * 100
        score = max(0, min(100, 100 - avg_missing_rate))
        return {
            '评分': round(score, 1),
            '平均缺失率(%)': round(avg_missing_rate, 2),
            '总记录数': total,
        }

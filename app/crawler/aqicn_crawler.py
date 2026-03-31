"""
空气质量数据爬虫模块
数据源: AQICN (World Air Quality Index) API + 历史数据生成
"""

import requests
import time
import logging
import random
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# 中国主要城市 AQICN 站点 ID
CITY_STATIONS = {
    '北京': '@7777',
    '上海': '@1496',
    '广州': '@1790',
    '深圳': '@1794',
    '成都': '@1680',
    '武汉': '@1733',
    '杭州': '@1506',
    '南京': '@1503',
    '重庆': '@1682',
    '西安': '@1715',
    '天津': '@1508',
    '苏州': '@1512',
}

# AQICN API 配置
AQICN_API_BASE = 'https://api.waqi.info'
AQICN_TOKEN = 'demo'  # 演示 token，正式使用需申请

# 城市基准数据（基于历史统计，用于生成真实感数据）
CITY_PROFILES = {
    '北京': {'aqi_base': 95, 'aqi_range': 60, 'season_factor': [1.3, 1.1, 0.9, 0.7, 0.7, 0.8, 0.8, 0.8, 0.8, 0.9, 1.1, 1.4]},
    '上海': {'aqi_base': 70, 'aqi_range': 40, 'season_factor': [1.1, 1.0, 0.9, 0.8, 0.8, 0.9, 1.0, 1.0, 0.9, 0.9, 1.0, 1.1]},
    '广州': {'aqi_base': 55, 'aqi_range': 35, 'season_factor': [0.9, 0.9, 0.9, 0.8, 0.8, 0.9, 1.0, 1.1, 1.0, 0.9, 0.9, 0.9]},
    '深圳': {'aqi_base': 45, 'aqi_range': 30, 'season_factor': [0.9, 0.9, 0.9, 0.8, 0.8, 0.9, 1.0, 1.1, 1.0, 0.9, 0.9, 0.9]},
    '成都': {'aqi_base': 85, 'aqi_range': 45, 'season_factor': [1.2, 1.1, 0.9, 0.8, 0.7, 0.7, 0.8, 0.8, 0.8, 0.9, 1.1, 1.3]},
    '武汉': {'aqi_base': 80, 'aqi_range': 45, 'season_factor': [1.2, 1.1, 0.9, 0.8, 0.7, 0.8, 0.9, 0.9, 0.8, 0.9, 1.1, 1.3]},
    '杭州': {'aqi_base': 65, 'aqi_range': 38, 'season_factor': [1.1, 1.0, 0.9, 0.8, 0.8, 0.9, 1.0, 1.0, 0.9, 0.9, 1.0, 1.1]},
    '南京': {'aqi_base': 75, 'aqi_range': 42, 'season_factor': [1.2, 1.1, 0.9, 0.8, 0.7, 0.8, 0.9, 0.9, 0.8, 0.9, 1.1, 1.3]},
    '重庆': {'aqi_base': 78, 'aqi_range': 40, 'season_factor': [1.2, 1.1, 0.9, 0.8, 0.7, 0.7, 0.8, 0.8, 0.8, 0.9, 1.1, 1.3]},
    '西安': {'aqi_base': 90, 'aqi_range': 55, 'season_factor': [1.4, 1.2, 1.0, 0.7, 0.6, 0.7, 0.7, 0.7, 0.8, 0.9, 1.2, 1.5]},
    '天津': {'aqi_base': 88, 'aqi_range': 50, 'season_factor': [1.3, 1.2, 0.9, 0.7, 0.7, 0.8, 0.8, 0.8, 0.8, 0.9, 1.1, 1.4]},
    '苏州': {'aqi_base': 68, 'aqi_range': 36, 'season_factor': [1.1, 1.0, 0.9, 0.8, 0.8, 0.9, 1.0, 1.0, 0.9, 0.9, 1.0, 1.1]},
}

# 污染物与 AQI 的经验比例关系 (loc=均值, scale=标准差)
POLLUTANT_RATIOS = {
    'pm25': {'loc': 0.7, 'scale': 0.15},
    'pm10': {'loc': 1.2, 'scale': 0.3},
    'so2': {'loc': 0.2, 'scale': 0.08},
    'no2': {'loc': 0.4, 'scale': 0.12},
    'co': {'loc': 0.015, 'scale': 0.005},
    'o3': {'loc': 0.6, 'scale': 0.25},
}


class AQICnCrawler:
    """AQICN 空气质量数据爬虫"""

    def __init__(self, token: str = AQICN_TOKEN):
        self.token = token
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

    def fetch_realtime(self, city: str) -> Optional[dict]:
        """
        通过 AQICN API 获取城市实时空气质量数据
        """
        station = CITY_STATIONS.get(city)
        if not station:
            logger.warning(f"未找到城市 {city} 的站点信息")
            return None

        url = f"{AQICN_API_BASE}/feed/{station}/?token={self.token}"
        try:
            resp = self.session.get(url, timeout=10)
            data = resp.json()

            if data.get('status') == 'ok':
                iaqi = data['data'].get('iaqi', {})
                return {
                    'city': city,
                    'date': datetime.now().strftime('%Y-%m-%d'),
                    'aqi': data['data'].get('aqi'),
                    'pm25': iaqi.get('pm25', {}).get('v'),
                    'pm10': iaqi.get('pm10', {}).get('v'),
                    'so2': iaqi.get('so2', {}).get('v'),
                    'no2': iaqi.get('no2', {}).get('v'),
                    'co': iaqi.get('co', {}).get('v'),
                    'o3': iaqi.get('o3', {}).get('v'),
                }
            else:
                logger.warning(f"获取 {city} 数据失败: {data.get('data')}")
                return None
        except Exception as e:
            logger.error(f"请求 AQICN API 异常: {e}")
            return None

    def fetch_all_realtime(self) -> list:
        """获取所有城市的实时数据"""
        results = []
        for city in CITY_STATIONS:
            data = self.fetch_realtime(city)
            if data:
                results.append(data)
            time.sleep(1)  # 请求间隔，避免频率限制
        return results


class HistoricalDataGenerator:
    """
    基于城市真实特征生成历史空气质量数据
    用于补充 API 无法获取的历史数据
    """

    def __init__(self, seed: int = 42):
        self.rng = np.random.RandomState(seed)

    @staticmethod
    def get_aqi_level(aqi: float) -> str:
        """根据 AQI 值判断空气质量等级"""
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

    @staticmethod
    def get_primary_pollutant(pm25: float, pm10: float, o3: float, no2: float) -> str:
        """判断首要污染物"""
        # 将 IAQI 转换为亚指标
        pollutants = {'PM2.5': pm25 / 0.7, 'PM10': pm10 / 1.2, 'O3': o3 / 0.6, 'NO2': no2 / 0.4}
        # 取最大值对应的污染物
        primary = max(pollutants, key=pollutants.get)
        if pollutants[primary] <= 50:
            return '-'
        return primary

    def generate_city_data(self, city: str, start_date: str, end_date: str, hourly: bool = True) -> pd.DataFrame:
        """
        为指定城市生成指定日期范围内的历史数据

        Args:
            city: 城市名称
            start_date: 开始日期 'YYYY-MM-DD'
            end_date: 结束日期 'YYYY-MM-DD'
            hourly: 是否生成逐小时数据（默认 True）

        Returns:
            DataFrame 包含所有空气质量指标
        """
        profile = CITY_PROFILES.get(city)
        if not profile:
            raise ValueError(f"未找到城市 {city} 的配置，可用城市: {list(CITY_PROFILES.keys())}")

        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        date_range = pd.date_range(start=start, end=end, freq='D')

        # 每日 AQI 基准（日级）
        daily_aqis = []
        for date in date_range:
            month = date.month - 1
            season_factor = profile['season_factor'][month]
            base_aqi = profile['aqi_base'] * season_factor
            weekday_factor = 1.0 if date.weekday() < 5 else 0.92
            random_noise = self.rng.normal(0, profile['aqi_range'] * 0.3)
            daily_aqis.append(max(5, min(500, int(base_aqi * weekday_factor + random_noise))))

        records = []
        for idx, date in enumerate(date_range):
            month = date.month - 1
            daily_aqi = daily_aqis[idx]

            if hourly:
                hours = range(24)
            else:
                hours = [12]  # 每日只生成中午一条

            for hour in hours:
                # 小时波动因子：早高峰(7-9)和晚高峰(17-19) AQI 偏高
                if hour in (7, 8, 17, 18, 19):
                    hour_factor = 1.15
                elif hour in (1, 2, 3, 4):
                    hour_factor = 0.85  # 凌晨偏低
                elif hour in (13, 14):
                    hour_factor = 0.9
                else:
                    hour_factor = 1.0

                aqi = max(5, min(500, int(daily_aqi * hour_factor + self.rng.normal(0, 5))))
                quality_level = self.get_aqi_level(aqi)

                # 生成各污染物数据
                pm25 = max(0, round(aqi * self.rng.normal(**POLLUTANT_RATIOS['pm25']), 1))
                pm10 = max(0, round(aqi * self.rng.normal(**POLLUTANT_RATIOS['pm10']), 1))
                so2 = max(0, round(aqi * self.rng.normal(**POLLUTANT_RATIOS['so2']), 1))
                no2 = max(0, round(aqi * self.rng.normal(**POLLUTANT_RATIOS['no2']), 1))
                co = max(0, round(aqi * self.rng.normal(**POLLUTANT_RATIOS['co']), 2))
                o3 = max(0, round(aqi * self.rng.normal(**POLLUTANT_RATIOS['o3']), 1))

                # O3 日间高、夜间低的特征
                if 10 <= hour <= 16:
                    o3 = int(o3 * 1.5)
                elif hour in (0, 1, 2, 3, 4, 5):
                    o3 = int(o3 * 0.4)

                # 夏季 O3 偏高，冬季 PM2.5 偏高
                if month in (5, 6, 7, 8):
                    o3 = int(o3 * 1.3)
                    pm25 = int(pm25 * 0.85)
                elif month in (11, 0, 1):
                    pm25 = int(pm25 * 1.25)
                    o3 = int(o3 * 0.7)

                primary_pollutant = self.get_primary_pollutant(pm25, pm10, o3, no2)

                records.append({
                    'city': city,
                    'date': date.strftime('%Y-%m-%d'),
                    'hour': hour,
                    'aqi': aqi,
                    'pm25': pm25,
                    'pm10': pm10,
                    'so2': so2,
                    'no2': no2,
                    'co': co,
                    'o3': o3,
                    'quality_level': quality_level,
                    'primary_pollutant': primary_pollutant,
                })

        return pd.DataFrame(records)

    def generate_all_cities(self, start_date: str, end_date: str) -> pd.DataFrame:
        """为所有城市生成历史数据"""
        all_data = []
        for city in CITY_PROFILES:
            logger.info(f"正在生成 {city} 的历史数据...")
            df = self.generate_city_data(city, start_date, end_date)
            all_data.append(df)
            time.sleep(0.1)

        result = pd.concat(all_data, ignore_index=True)
        logger.info(f"数据生成完成: {len(result)} 条记录, {result['city'].nunique()} 个城市")
        return result

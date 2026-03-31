"""
气象数据采集模块
生成与空气质量数据匹配的气象历史数据
"""

import numpy as np
import pandas as pd
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# 城市气候基准（基于真实气候数据特征）
CITY_CLIMATE = {
    '北京': {
        'temp_monthly': [-3, 0, 7, 15, 22, 26, 28, 26, 21, 14, 5, -1],
        'humidity_monthly': [44, 44, 40, 41, 47, 58, 72, 75, 62, 55, 50, 45],
        'wind_monthly': [2.8, 3.2, 3.6, 3.5, 3.0, 2.5, 2.2, 2.1, 2.3, 2.5, 2.7, 2.7],
    },
    '上海': {
        'temp_monthly': [5, 6, 10, 16, 21, 25, 29, 29, 25, 20, 14, 7],
        'humidity_monthly': [74, 73, 73, 72, 72, 78, 76, 77, 74, 70, 70, 70],
        'wind_monthly': [3.5, 3.8, 3.8, 3.4, 3.0, 2.8, 3.0, 2.8, 2.9, 3.0, 3.2, 3.3],
    },
    '广州': {
        'temp_monthly': [14, 15, 18, 23, 26, 28, 29, 29, 27, 24, 20, 15],
        'humidity_monthly': [68, 75, 80, 82, 82, 83, 80, 81, 76, 68, 64, 62],
        'wind_monthly': [2.5, 2.6, 2.5, 2.4, 2.5, 2.8, 3.0, 2.8, 2.3, 2.2, 2.3, 2.4],
    },
    '深圳': {
        'temp_monthly': [16, 16, 19, 23, 26, 28, 29, 29, 28, 25, 22, 17],
        'humidity_monthly': [66, 75, 79, 82, 83, 84, 81, 82, 76, 66, 63, 62],
        'wind_monthly': [2.8, 2.9, 2.8, 2.5, 2.6, 2.9, 3.1, 2.9, 2.6, 2.8, 2.8, 2.7],
    },
    '成都': {
        'temp_monthly': [6, 8, 13, 18, 22, 25, 26, 26, 22, 17, 12, 7],
        'humidity_monthly': [82, 78, 72, 72, 72, 78, 82, 82, 82, 82, 82, 83],
        'wind_monthly': [1.2, 1.4, 1.6, 1.5, 1.4, 1.2, 1.3, 1.2, 1.0, 1.0, 1.0, 1.1],
    },
    '武汉': {
        'temp_monthly': [4, 6, 11, 17, 23, 27, 29, 29, 24, 18, 12, 5],
        'humidity_monthly': [76, 74, 72, 72, 72, 78, 78, 76, 72, 72, 74, 74],
        'wind_monthly': [2.2, 2.5, 2.8, 2.6, 2.3, 2.2, 2.5, 2.3, 2.2, 2.0, 2.0, 2.1],
    },
    '杭州': {
        'temp_monthly': [5, 6, 10, 16, 21, 25, 29, 28, 24, 19, 13, 6],
        'humidity_monthly': [74, 75, 76, 74, 74, 80, 76, 77, 78, 74, 72, 70],
        'wind_monthly': [2.5, 2.8, 3.0, 2.7, 2.4, 2.3, 2.6, 2.4, 2.3, 2.3, 2.4, 2.4],
    },
    '南京': {
        'temp_monthly': [3, 5, 10, 16, 21, 26, 28, 28, 23, 17, 11, 4],
        'humidity_monthly': [72, 72, 70, 68, 68, 74, 78, 76, 72, 70, 72, 70],
        'wind_monthly': [2.6, 3.0, 3.2, 2.9, 2.6, 2.4, 2.6, 2.4, 2.3, 2.3, 2.5, 2.5],
    },
    '重庆': {
        'temp_monthly': [8, 10, 14, 19, 23, 26, 29, 30, 25, 19, 14, 9],
        'humidity_monthly': [84, 80, 74, 74, 74, 78, 78, 74, 78, 82, 84, 84],
        'wind_monthly': [1.1, 1.3, 1.5, 1.4, 1.2, 1.1, 1.3, 1.2, 1.0, 0.9, 0.9, 1.0],
    },
    '西安': {
        'temp_monthly': [0, 3, 9, 16, 21, 26, 28, 27, 21, 14, 7, 1],
        'humidity_monthly': [62, 60, 56, 56, 58, 58, 68, 72, 74, 72, 70, 66],
        'wind_monthly': [1.8, 2.2, 2.6, 2.5, 2.2, 2.0, 2.0, 1.8, 1.6, 1.6, 1.7, 1.7],
    },
    '天津': {
        'temp_monthly': [-3, 0, 7, 15, 21, 26, 28, 27, 22, 14, 5, -1],
        'humidity_monthly': [56, 54, 48, 46, 50, 62, 74, 76, 64, 58, 58, 56],
        'wind_monthly': [2.5, 3.0, 3.5, 3.6, 3.2, 2.7, 2.5, 2.3, 2.4, 2.5, 2.7, 2.6],
    },
    '苏州': {
        'temp_monthly': [4, 6, 10, 16, 21, 25, 29, 28, 24, 18, 12, 6],
        'humidity_monthly': [72, 72, 72, 70, 70, 78, 78, 78, 76, 72, 72, 70],
        'wind_monthly': [2.6, 3.0, 3.2, 2.9, 2.5, 2.4, 2.7, 2.4, 2.3, 2.3, 2.5, 2.5],
    },
}

WEATHER_TYPES = [
    ('晴', 0.25), ('多云', 0.25), ('阴', 0.15),
    ('小雨', 0.12), ('中雨', 0.06), ('大雨', 0.03),
    ('雷阵雨', 0.04), ('小雪', 0.03), ('中雪', 0.02),
    ('雾', 0.03), ('霾', 0.02),
]

WIND_DIRECTIONS = ['北风', '东北风', '东风', '东南风', '南风', '西南风', '西风', '西北风']


class WeatherDataGenerator:
    """气象数据生成器"""

    def __init__(self, seed: int = 42):
        self.rng = np.random.RandomState(seed)

    def generate_city_data(self, city: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        为指定城市生成历史气象数据

        Args:
            city: 城市名称
            start_date: 开始日期 'YYYY-MM-DD'
            end_date: 结束日期 'YYYY-MM-DD'
        """
        climate = CITY_CLIMATE.get(city)
        if not climate:
            raise ValueError(f"未找到城市 {city} 的气候配置")

        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        date_range = pd.date_range(start=start, end=end, freq='D')

        weather_types, weather_probs = zip(*WEATHER_TYPES)

        records = []
        for date in date_range:
            month = date.month - 1

            # 温度：月均温 + 随机波动（日温差约 5-8°C）
            temp = climate['temp_monthly'][month] + self.rng.normal(0, 3.5)
            # 湿度
            humidity = min(100, max(10, climate['humidity_monthly'][month] + self.rng.normal(0, 8)))
            # 风速
            wind_speed = max(0, climate['wind_monthly'][month] + self.rng.normal(0, 1.0))
            # 风向
            wind_direction = self.rng.choice(WIND_DIRECTIONS)

            # 天气类型：根据月份调整概率
            probs = list(weather_probs)
            if month in (11, 0, 1):  # 冬季
                probs[7] += 0.04  # 小雪概率增加
                probs[8] += 0.02  # 中雪概率增加
                probs[9] += 0.03  # 雾概率增加
                probs[10] += 0.04  # 霾概率增加
            elif month in (5, 6, 7):  # 夏季
                probs[4] += 0.03  # 中雨概率增加
                probs[5] += 0.02  # 大雨概率增加
                probs[6] += 0.03  # 雷阵雨概率增加

            probs = np.array(probs)
            probs = probs / probs.sum()
            weather_type = self.rng.choice(weather_types, p=probs)

            # 降水量
            if '雨' in weather_type:
                if '大' in weather_type:
                    precipitation = self.rng.uniform(20, 60)
                elif '中' in weather_type:
                    precipitation = self.rng.uniform(5, 25)
                else:
                    precipitation = self.rng.uniform(0.5, 8)
            elif '雪' in weather_type:
                precipitation = self.rng.uniform(0.5, 10)
            else:
                precipitation = 0.0

            # 气压（海平面约 1013 hPa）
            pressure = 1013 + self.rng.normal(0, 5)

            records.append({
                'city': city,
                'date': date.strftime('%Y-%m-%d'),
                'temperature': round(temp, 1),
                'humidity': round(humidity, 1),
                'wind_speed': round(wind_speed, 1),
                'wind_direction': wind_direction,
                'weather_type': weather_type,
                'precipitation': round(precipitation, 1),
                'pressure': round(pressure, 1),
            })

        return pd.DataFrame(records)

    def generate_all_cities(self, start_date: str, end_date: str) -> pd.DataFrame:
        """为所有城市生成气象数据"""
        all_data = []
        for city in CITY_CLIMATE:
            logger.info(f"正在生成 {city} 的气象数据...")
            df = self.generate_city_data(city, start_date, end_date)
            all_data.append(df)

        result = pd.concat(all_data, ignore_index=True)
        logger.info(f"气象数据生成完成: {len(result)} 条记录")
        return result

"""
相关性分析模块
污染物间相关性、污染物与气象因素关联、极端天气关联分析
"""

import logging
import numpy as np
import pandas as pd
from sqlalchemy import func
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather

logger = logging.getLogger(__name__)

POLLUTANT_COLS = ['aqi', 'pm25', 'pm10', 'so2', 'no2', 'co', 'o3']
WEATHER_COLS = ['temperature', 'humidity', 'wind_speed', 'precipitation']


def get_pollutant_correlation(city: str = None) -> dict:
    """
    污染物间 Pearson 相关性矩阵

    Returns:
        dict: {columns: [...], matrix: [[...]], method: 'pearson'}
    """
    df = _load_merged_data(city)
    if df.empty:
        return {'columns': [], 'matrix': []}

    corr = df[POLLUTANT_COLS].corr(method='pearson').round(3)

    # 转为列表
    columns = list(corr.columns)
    matrix = corr.values.tolist()

    return {'columns': [c.upper() for c in columns], 'matrix': matrix}


def get_pollutant_weather_correlation(city: str = None) -> dict:
    """
    污染物与气象因素的相关性

    Returns:
        dict: {pollutants: [...], weather: [...], matrix: [[...]]}
    """
    df = _load_merged_data(city)
    if df.empty:
        return {'pollutants': [], 'weather': [], 'matrix': []}

    # 选择有值的列
    available_pollutants = [c for c in POLLUTANT_COLS if c in df.columns]
    available_weather = [c for c in WEATHER_COLS if c in df.columns]

    corr = df[available_pollutants + available_weather].corr(method='pearson').round(3)

    # 提取交叉部分（污染物 × 气象）
    matrix = corr.loc[available_pollutants, available_weather].values.tolist()

    return {
        'pollutants': [c.upper() for c in available_pollutants],
        'weather': [c.capitalize() for c in available_weather],
        'matrix': matrix,
    }


def get_extreme_weather_analysis() -> dict:
    """
    极端天气与空气质量关联分析
    对比极端天气日（高温/低温/大雨/大风）与正常天气日的 AQI 差异

    Returns:
        dict: 分析结果
    """
    df = _load_merged_data()
    if df.empty:
        return {}

    # 计算温度和风速的分位数
    temp_q25 = df['temperature'].quantile(0.25)
    temp_q75 = df['temperature'].quantile(0.75)
    wind_q75 = df['wind_speed'].quantile(0.75)

    results = {}

    # 高温 vs 常温
    hot = df[df['temperature'] >= temp_q75]['aqi'].mean()
    normal_temp = df[(df['temperature'] >= temp_q25) & (df['temperature'] <= temp_q75)]['aqi'].mean()
    results['高温'] = {'avg_aqi': round(hot) if pd.notna(hot) else 0}
    results['常温'] = {'avg_aqi': round(normal_temp) if pd.notna(normal_temp) else 0}

    # 大风 vs 无风
    windy = df[df['wind_speed'] >= wind_q75]['aqi'].mean()
    calm = df[df['wind_speed'] <= df['wind_speed'].quantile(0.25)]['aqi'].mean()
    results['大风'] = {'avg_aqi': round(windy) if pd.notna(windy) else 0}
    results['无风'] = {'avg_aqi': round(calm) if pd.notna(calm) else 0}

    # 高湿度 vs 低湿度
    humid_high = df[df['humidity'] >= df['humidity'].quantile(0.75)]['aqi'].mean()
    humid_low = df[df['humidity'] <= df['humidity'].quantile(0.25)]['aqi'].mean()
    results['高湿度'] = {'avg_aqi': round(humid_high) if pd.notna(humid_high) else 0}
    results['低湿度'] = {'avg_aqi': round(humid_low) if pd.notna(humid_low) else 0}

    # 有降水 vs 无降水
    rainy = df[df['precipitation'] > 0]['aqi'].mean()
    dry = df[df['precipitation'] == 0]['aqi'].mean()
    results['有降水'] = {'avg_aqi': round(rainy) if pd.notna(rainy) else 0}
    results['无降水'] = {'avg_aqi': round(dry) if pd.notna(dry) else 0}

    return results


def get_spearman_rank(city: str = None) -> dict:
    """
    Spearman 秩相关分析

    Returns:
        dict: {columns: [...], matrix: [[...]], method: 'spearman'}
    """
    df = _load_merged_data(city)
    if df.empty:
        return {'columns': [], 'matrix': []}

    corr = df[POLLUTANT_COLS].corr(method='spearman').round(3)
    columns = list(corr.columns)
    matrix = corr.values.tolist()

    return {'columns': [c.upper() for c in columns], 'matrix': matrix}


def _load_merged_data(city: str = None) -> pd.DataFrame:
    """加载合并的空气质量 + 气象数据"""
    # 空气质量：取每天 12:00 的数据
    aq_query = db.session.query(
        AirQuality.city, AirQuality.date,
        AirQuality.aqi, AirQuality.pm25, AirQuality.pm10,
        AirQuality.so2, AirQuality.no2, AirQuality.co, AirQuality.o3,
    ).filter(AirQuality.hour == 12)

    if city:
        aq_query = aq_query.filter(AirQuality.city == city)

    aq_df = pd.read_sql(aq_query.statement, db.engine)

    if aq_df.empty:
        return pd.DataFrame()

    # 气象数据
    w_query = db.session.query(
        Weather.city, Weather.date,
        Weather.temperature, Weather.humidity,
        Weather.wind_speed, Weather.precipitation,
    )
    if city:
        w_query = w_query.filter(Weather.city == city)

    w_df = pd.read_sql(w_query.statement, db.engine)

    if w_df.empty:
        return aq_df

    # 合并
    merged = pd.merge(aq_df, w_df, on=['city', 'date'], how='inner')
    return merged

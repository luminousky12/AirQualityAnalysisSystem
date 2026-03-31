"""
趋势分析模块
AQI 时间序列趋势、月度/季节性变化、污染物趋势
"""

import logging
import pandas as pd
import numpy as np
from sqlalchemy import func
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather

logger = logging.getLogger(__name__)

POLLUTANT_COLS = ['pm25', 'pm10', 'so2', 'no2', 'co', 'o3']


def get_city_trend(city: str, days: int = 30) -> dict:
    """
    获取指定城市近 N 天的 AQI 日均值趋势

    Returns:
        dict: {dates: [], aqi_values: [], pollutant_values: {pm25: [], ...}}
    """
    from datetime import timedelta

    end_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not end_date:
        return {'dates': [], 'aqi_values': [], 'pollutant_values': {}}

    start_date = end_date - timedelta(days=days)

    rows = db.session.query(
        AirQuality.date, func.avg(AirQuality.aqi),
        func.avg(AirQuality.pm25), func.avg(AirQuality.pm10),
        func.avg(AirQuality.so2), func.avg(AirQuality.no2),
        func.avg(AirQuality.co), func.avg(AirQuality.o3),
    ).filter(
        AirQuality.city == city,
        AirQuality.date >= start_date,
        AirQuality.date <= end_date,
    ).group_by(AirQuality.date).order_by(AirQuality.date).all()

    dates = [r[0].strftime('%m-%d') for r in rows]
    aqi_values = [round(r[1]) if r[1] else 0 for r in rows]
    pollutant_values = {
        'pm25': [round(r[2], 1) if r[2] else 0 for r in rows],
        'pm10': [round(r[3], 1) if r[3] else 0 for r in rows],
        'so2': [round(r[4], 1) if r[4] else 0 for r in rows],
        'no2': [round(r[5], 1) if r[5] else 0 for r in rows],
        'co': [round(r[6], 2) if r[6] else 0 for r in rows],
        'o3': [round(r[7], 1) if r[7] else 0 for r in rows],
    }

    return {'dates': dates, 'aqi_values': aqi_values, 'pollutant_values': pollutant_values}


def get_monthly_trend(city: str = None) -> dict:
    """
    获取月度 AQI 趋势（所有城市或指定城市）

    Returns:
        dict: {months: [], city_data: {city: [values]}}
    """
    query = db.session.query(
        AirQuality.city,
        func.date_format(AirQuality.date, '%Y-%m').label('month'),
        func.avg(AirQuality.aqi).label('avg_aqi'),
    )

    if city:
        query = query.filter(AirQuality.city == city)

    rows = query.group_by(
        AirQuality.city,
        func.date_format(AirQuality.date, '%Y-%m')
    ).order_by(
        AirQuality.city,
        func.date_format(AirQuality.date, '%Y-%m')
    ).all()

    months = sorted(set(r[1] for r in rows))
    cities = sorted(set(r[0] for r in rows))

    city_data = {c: [] for c in cities}
    month_map = {m: i for i, m in enumerate(months)}

    for city, month, avg_aqi in rows:
        idx = month_map.get(month)
        if idx is not None:
            lst = city_data.get(city)
            if lst is None:
                city_data[city] = [None] * len(months)
                lst = city_data[city]
            elif len(lst) < len(months):
                city_data[city] = lst + [None] * (len(months) - len(lst))
                lst = city_data[city]
            lst[idx] = round(avg_aqi) if avg_aqi else None

    return {'months': months, 'city_data': city_data}


def get_seasonal_analysis(city: str = None) -> dict:
    """
    季节性分析：各季节 AQI 均值对比

    Returns:
        dict: {seasons: [春,夏,秋,冬], city_data: {city: [values]}}
    """
    season_map = {3: '春', 4: '春', 5: '春', 6: '夏', 7: '夏', 8: '夏',
                  9: '秋', 10: '秋', 11: '秋', 12: '冬', 1: '冬', 2: '冬'}

    query = db.session.query(
        AirQuality.city,
        func.extract('month', AirQuality.date).label('month'),
        func.avg(AirQuality.aqi).label('avg_aqi'),
    )
    if city:
        query = query.filter(AirQuality.city == city)

    rows = query.group_by(AirQuality.city, func.extract('month', AirQuality.date)).all()

    seasons = ['春', '夏', '秋', '冬']
    season_order = {s: i for i, s in enumerate(seasons)}

    # 按城市聚合到季节
    city_season = {}
    for city_name, month, avg_aqi in rows:
        month = int(month)
        season = season_map.get(month)
        if season and avg_aqi:
            city_season.setdefault(city_name, {}).setdefault(season, []).append(avg_aqi)

    city_data = {}
    for city_name, season_vals in city_season.items():
        city_data[city_name] = [
            round(np.mean(season_vals.get(s, [0]))) for s in seasons
        ]

    return {'seasons': seasons, 'city_data': city_data}


def get_pollutant_trend(city: str, days: int = 30) -> dict:
    """
    获取各污染物趋势（日均）

    Returns:
        dict: {dates: [], pollutants: {pm25: [...], ...}}
    """
    from datetime import timedelta

    end_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not end_date:
        return {'dates': [], 'pollutants': {}}

    start_date = end_date - timedelta(days=days)

    rows = db.session.query(
        AirQuality.date,
        func.avg(AirQuality.pm25),
        func.avg(AirQuality.pm10),
        func.avg(AirQuality.so2),
        func.avg(AirQuality.no2),
        func.avg(AirQuality.co),
        func.avg(AirQuality.o3),
    ).filter(
        AirQuality.city == city,
        AirQuality.date >= start_date,
        AirQuality.date <= end_date,
    ).group_by(AirQuality.date).order_by(AirQuality.date).all()

    return {
        'dates': [r[0].strftime('%m-%d') for r in rows],
        'pollutants': {
            'PM2.5': [round(r[1], 1) if r[1] else 0 for r in rows],
            'PM10': [round(r[2], 1) if r[2] else 0 for r in rows],
            'SO2': [round(r[3], 1) if r[3] else 0 for r in rows],
            'NO2': [round(r[4], 1) if r[4] else 0 for r in rows],
            'CO': [round(r[5], 2) if r[5] else 0 for r in rows],
            'O3': [round(r[6], 1) if r[6] else 0 for r in rows],
        }
    }


def get_hourly_pattern(city: str) -> dict:
    """
    24 小时 AQI 变化规律（多天平均值）

    Returns:
        dict: {hours: [0..23], aqi_values: [...]}
    """
    rows = db.session.query(
        AirQuality.hour,
        func.avg(AirQuality.aqi),
    ).filter(
        AirQuality.city == city,
    ).group_by(AirQuality.hour).order_by(AirQuality.hour).all()

    return {
        'hours': [r[0] for r in rows],
        'aqi_values': [round(r[1]) if r[1] else 0 for r in rows],
    }

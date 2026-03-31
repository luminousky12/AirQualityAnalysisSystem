"""
对比分析模块
多城市 AQI 排名、区域对比、各污染物横向对比
"""

import logging
from sqlalchemy import func
from app.extensions import db
from app.models.air_quality import AirQuality

logger = logging.getLogger(__name__)

# 区域划分
REGIONS = {
    '华北': ['北京', '天津'],
    '华东': ['上海', '南京', '杭州', '苏州'],
    '华南': ['广州', '深圳'],
    '西南': ['成都', '重庆'],
    '华中': ['武汉'],
    '西北': ['西安'],
}


def get_city_ranking(limit: int = 12) -> list:
    """
    各城市 AQI 均值排名（最新一天 12:00）

    Returns:
        list: [{city, aqi, quality_level}, ...] 按 AQI 降序
    """
    latest_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not latest_date:
        return []

    rows = db.session.query(
        AirQuality.city,
        func.avg(AirQuality.aqi).label('avg_aqi'),
    ).filter(
        AirQuality.date == latest_date,
        AirQuality.hour == 12,
    ).group_by(AirQuality.city).order_by(func.avg(AirQuality.aqi).desc()).limit(limit).all()

    return [{'city': r[0], 'aqi': round(r[1]), 'quality_level': _aqi_level(round(r[1]))} for r in rows]


def get_city_pollutant_comparison(cities: list = None) -> dict:
    """
    各城市各污染物均值对比

    Returns:
        dict: {cities: [], pollutants: {pm25: [...], ...}}
    """
    latest_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not latest_date:
        return {'cities': [], 'pollutants': {}}

    query = db.session.query(
        AirQuality.city,
        func.avg(AirQuality.pm25), func.avg(AirQuality.pm10),
        func.avg(AirQuality.so2), func.avg(AirQuality.no2),
        func.avg(AirQuality.co), func.avg(AirQuality.o3),
    ).filter(
        AirQuality.date == latest_date,
        AirQuality.hour == 12,
    )

    if cities:
        query = query.filter(AirQuality.city.in_(cities))

    rows = query.group_by(AirQuality.city).order_by(func.avg(AirQuality.aqi).desc()).all()

    return {
        'cities': [r[0] for r in rows],
        'pollutants': {
            'PM2.5': [round(r[1], 1) if r[1] else 0 for r in rows],
            'PM10': [round(r[2], 1) if r[2] else 0 for r in rows],
            'SO2': [round(r[3], 1) if r[3] else 0 for r in rows],
            'NO2': [round(r[4], 1) if r[4] else 0 for r in rows],
            'CO': [round(r[5], 2) if r[5] else 0 for r in rows],
            'O3': [round(r[6], 1) if r[6] else 0 for r in rows],
        }
    }


def get_regional_comparison() -> dict:
    """
    区域 AQI 对比分析

    Returns:
        dict: {regions: [华北, 华东, ...], avg_aqi: [...], city_count: [...]}
    """
    latest_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not latest_date:
        return {'regions': [], 'avg_aqi': [], 'city_count': []}

    region_data = []
    for region, cities in REGIONS.items():
        avg = db.session.query(func.avg(AirQuality.aqi)).filter(
            AirQuality.city.in_(cities),
            AirQuality.date == latest_date,
            AirQuality.hour == 12,
        ).scalar()

        region_data.append({
            'region': region,
            'avg_aqi': round(avg) if avg else 0,
            'city_count': len(cities),
            'cities': cities,
        })

    region_data.sort(key=lambda x: x['avg_aqi'], reverse=True)

    return {
        'regions': [r['region'] for r in region_data],
        'avg_aqi': [r['avg_aqi'] for r in region_data],
        'city_count': [r['city_count'] for r in region_data],
        'cities_list': [r['cities'] for r in region_data],
    }


def get_multi_city_daily(cities: list, days: int = 7) -> dict:
    """
    多城市每日 AQI 对比

    Returns:
        dict: {dates: [], series: [{name: city, values: []}, ...]}
    """
    from datetime import timedelta

    end_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not end_date:
        return {'dates': [], 'series': []}

    start_date = end_date - timedelta(days=days)

    rows = db.session.query(
        AirQuality.city,
        AirQuality.date,
        func.avg(AirQuality.aqi),
    ).filter(
        AirQuality.city.in_(cities),
        AirQuality.date >= start_date,
        AirQuality.date <= end_date,
    ).group_by(AirQuality.city, AirQuality.date).order_by(AirQuality.date).all()

    dates = sorted(set(r[1].strftime('%m-%d') for r in rows))
    city_series = {}
    for city, date, avg_aqi in rows:
        city_series.setdefault(city, [None] * len(dates))
        date_str = date.strftime('%m-%d')
        if date_str in dates:
            city_series[city][dates.index(date_str)] = round(avg_aqi) if avg_aqi else None

    series = [{'name': city, 'values': vals} for city, vals in city_series.items()]
    return {'dates': dates, 'series': series}


def get_quality_distribution() -> dict:
    """
    各城市空气质量等级分布

    Returns:
        dict: {cities: [], levels: {优: [count_per_city, ...], ...}}
    """
    latest_date = db.session.query(func.max(AirQuality.date)).scalar()
    if not latest_date:
        return {'cities': [], 'levels': {}}

    rows = db.session.query(
        AirQuality.city,
        AirQuality.quality_level,
        func.count(AirQuality.id),
    ).filter(
        AirQuality.date == latest_date,
        AirQuality.hour == 12,
    ).group_by(AirQuality.city, AirQuality.quality_level).all()

    cities = sorted(set(r[0] for r in rows))
    levels = ['优', '良', '轻度污染', '中度污染', '重度污染', '严重污染']
    level_data = {level: [0] * len(cities) for level in levels}

    for city, level, count in rows:
        if city in cities and level in level_data:
            level_data[level][cities.index(city)] = count

    return {'cities': cities, 'levels': level_data}


def _aqi_level(aqi: int) -> str:
    if aqi <= 50: return '优'
    elif aqi <= 100: return '良'
    elif aqi <= 150: return '轻度污染'
    elif aqi <= 200: return '中度污染'
    elif aqi <= 300: return '重度污染'
    return '严重污染'

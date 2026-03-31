import json
from flask import render_template
from sqlalchemy import func, extract
from app.routes.dashboard import bp
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather


@bp.route('/')
def index():
    """系统首页 / 仪表盘"""
    # 统计数据
    stats = get_dashboard_stats()

    # 最近数据（取每个城市最新的一条日均值）
    recent_data = get_recent_data()

    return render_template('dashboard/index.html', stats=stats, recent_data=recent_data)


def get_dashboard_stats():
    """获取仪表盘统计信息"""
    total_records = AirQuality.query.count()
    city_count = db.session.query(func.count(func.distinct(AirQuality.city))).scalar() or 0

    # 最新一天的平均 AQI（取 12:00 的数据作为日均值）
    latest_date = db.session.query(func.max(AirQuality.date)).scalar()
    avg_aqi = 0
    if latest_date:
        avg_aqi = db.session.query(func.avg(AirQuality.aqi)).filter(
            AirQuality.date == latest_date,
            AirQuality.hour == 12
        ).scalar() or 0
        avg_aqi = round(avg_aqi)

    # 数据日期范围
    date_start = db.session.query(func.min(AirQuality.date)).scalar()
    date_end = db.session.query(func.max(AirQuality.date)).scalar()

    # 各城市 AQI 日均值（最新一天 12:00）
    city_aqi = []
    if latest_date:
        rows = db.session.query(
            AirQuality.city, func.avg(AirQuality.aqi)
        ).filter(
            AirQuality.date == latest_date,
            AirQuality.hour == 12
        ).group_by(AirQuality.city).order_by(func.avg(AirQuality.aqi).desc()).all()

        city_aqi = [{'city': r[0], 'aqi': round(r[1])} for r in rows]

    # 污染等级分布（最新一天 12:00）
    level_dist = []
    if latest_date:
        rows = db.session.query(
            AirQuality.quality_level, func.count(AirQuality.id)
        ).filter(
            AirQuality.date == latest_date,
            AirQuality.hour == 12
        ).group_by(AirQuality.quality_level).all()
        level_dist = [{'name': r[0], 'value': r[1]} for r in rows]

    # 最近7天 AQI 趋势（取 3 个代表城市，12:00 数据）
    trend_data = {}
    if date_end:
        from datetime import timedelta
        for city in ['北京', '上海', '广州']:
            start = date_end - timedelta(days=6)
            rows = db.session.query(
                AirQuality.date, AirQuality.aqi
            ).filter(
                AirQuality.city == city,
                AirQuality.date >= start,
                AirQuality.hour == 12
            ).order_by(AirQuality.date).all()
            trend_data[city] = {
                'dates': [r[0].strftime('%m-%d') for r in rows],
                'values': [r[1] for r in rows],
            }

    # 主要污染物均值（最新一天 12:00）
    pollutant_avg = {}
    if latest_date:
        for col in ['pm25', 'pm10', 'so2', 'no2', 'o3']:
            val = db.session.query(func.avg(getattr(AirQuality, col))).filter(
                AirQuality.date == latest_date,
                AirQuality.hour == 12
            ).scalar() or 0
            pollutant_avg[col] = round(val, 1)
        co_val = db.session.query(func.avg(AirQuality.co)).filter(
            AirQuality.date == latest_date,
            AirQuality.hour == 12
        ).scalar() or 0
        pollutant_avg['co'] = round(co_val, 2)

    return {
        'total_records': total_records,
        'city_count': city_count,
        'avg_aqi': avg_aqi,
        'date_start': str(date_start) if date_start else None,
        'date_end': str(date_end) if date_end else None,
        'city_aqi': city_aqi,
        'level_dist': level_dist,
        'trend_data': trend_data,
        'pollutant_avg': pollutant_avg,
    }


def get_recent_data():
    """获取各城市最新数据"""
    # 子查询：每个城市最新的日期
    latest_dates = db.session.query(
        AirQuality.city, func.max(AirQuality.date).label('max_date')
    ).group_by(AirQuality.city).subquery()

    # 取最新日期 12:00 的数据
    rows = db.session.query(AirQuality).join(
        latest_dates,
        (AirQuality.city == latest_dates.c.city) & (AirQuality.date == latest_dates.c.max_date)
    ).filter(AirQuality.hour == 12).order_by(AirQuality.aqi.desc()).all()

    return [r.to_dict() for r in rows]

"""
分析 API 路由
提供数据分析、可视化、预测的 JSON 接口
"""

from flask import Blueprint, jsonify, request, Response
import csv
import io

from app.extensions import db
from app.models.air_quality import AirQuality
from sqlalchemy import func

bp = Blueprint('api', __name__, url_prefix='/api')


@bp.route('/trend/city')
def api_city_trend():
    """城市 AQI 趋势"""
    city = request.args.get('city', '北京')
    days = int(request.args.get('days', 30))
    from app.analysis.trend import get_city_trend
    data = get_city_trend(city, days)
    return jsonify(data)


@bp.route('/trend/monthly')
def api_monthly_trend():
    """月度趋势"""
    city = request.args.get('city', None)
    from app.analysis.trend import get_monthly_trend
    data = get_monthly_trend(city)
    return jsonify(data)


@bp.route('/trend/seasonal')
def api_seasonal():
    """季节性分析"""
    city = request.args.get('city', None)
    from app.analysis.trend import get_seasonal_analysis
    data = get_seasonal_analysis(city)
    return jsonify(data)


@bp.route('/trend/hourly')
def api_hourly_pattern():
    """24小时变化规律"""
    city = request.args.get('city', '北京')
    from app.analysis.trend import get_hourly_pattern
    data = get_hourly_pattern(city)
    return jsonify(data)


@bp.route('/comparison/ranking')
def api_city_ranking():
    """城市排名"""
    from app.analysis.comparison import get_city_ranking
    data = get_city_ranking()
    return jsonify(data)


@bp.route('/comparison/pollutant')
def api_pollutant_comparison():
    """各城市污染物对比"""
    cities = request.args.getlist('cities[]')
    from app.analysis.comparison import get_city_pollutant_comparison
    data = get_city_pollutant_comparison(cities if cities else None)
    return jsonify(data)


@bp.route('/comparison/regional')
def api_regional_comparison():
    """区域对比"""
    from app.analysis.comparison import get_regional_comparison
    data = get_regional_comparison()
    return jsonify(data)


@bp.route('/comparison/multi_city')
def api_multi_city_daily():
    """多城市每日对比"""
    cities = request.args.getlist('cities[]')
    days = int(request.args.get('days', 7))
    if not cities:
        cities = ['北京', '上海', '广州', '深圳', '成都']
    from app.analysis.comparison import get_multi_city_daily
    data = get_multi_city_daily(cities, days)
    return jsonify(data)


@bp.route('/comparison/quality_dist')
def api_quality_distribution():
    """空气质量等级分布"""
    from app.analysis.comparison import get_quality_distribution
    data = get_quality_distribution()
    return jsonify(data)


@bp.route('/comparison/boxplot')
def api_city_boxplot():
    """各城市 AQI 分布箱线图数据"""
    import numpy as np
    from app.models.air_quality import AirQuality

    rows = db.session.query(
        AirQuality.city, AirQuality.aqi
    ).filter(
        AirQuality.aqi.isnot(None)
    ).all()

    city_aqi = {}
    for city, aqi in rows:
        city_aqi.setdefault(city, []).append(aqi)

    cities = sorted(city_aqi.keys())
    box_data = []
    for c in cities:
        vals = np.array(city_aqi[c])
        q1 = np.percentile(vals, 25)
        q2 = np.percentile(vals, 50)
        q3 = np.percentile(vals, 75)
        iqr = q3 - q1
        lower = max(np.min(vals), q1 - 1.5 * iqr)
        upper = min(np.max(vals), q3 + 1.5 * iqr)
        box_data.append({
            'city': c,
            'min': float(np.min(vals)),
            'Q1': float(q1),
            'median': float(q2),
            'Q3': float(q3),
            'max': float(np.max(vals)),
            'lower_whisker': float(lower),
            'upper_whisker': float(upper),
            'mean': float(np.mean(vals))
        })

    return jsonify({'cities': cities, 'box_data': box_data})


@bp.route('/correlation/pollutant')
def api_pollutant_correlation():
    """污染物相关性矩阵"""
    city = request.args.get('city', None)
    from app.analysis.correlation import get_pollutant_correlation
    data = get_pollutant_correlation(city)
    return jsonify(data)


@bp.route('/correlation/weather')
def api_weather_correlation():
    """污染物与气象相关性"""
    city = request.args.get('city', None)
    from app.analysis.correlation import get_pollutant_weather_correlation
    data = get_pollutant_weather_correlation(city)
    return jsonify(data)


@bp.route('/correlation/extreme_weather')
def api_extreme_weather():
    """极端天气关联分析"""
    from app.analysis.correlation import get_extreme_weather_analysis
    data = get_extreme_weather_analysis()
    return jsonify(data)


@bp.route('/correlation/scatter')
def api_pollutant_scatter():
    """PM2.5 vs PM10 散点图数据"""
    from app.models.air_quality import AirQuality
    import random

    rows = db.session.query(
        AirQuality.city, AirQuality.pm25, AirQuality.pm10, AirQuality.aqi
    ).filter(
        AirQuality.pm25.isnot(None),
        AirQuality.pm10.isnot(None)
    ).limit(3000).all()

    # 按城市分组采样
    city_data = {}
    for city, pm25, pm10, aqi in rows:
        city_data.setdefault(city, []).append({'pm25': pm25, 'pm10': pm10, 'aqi': aqi})

    series = []
    rng = random.Random(42)
    for city, points in sorted(city_data.items()):
        sample = rng.sample(points, min(200, len(points)))
        series.append({
            'name': city,
            'data': sample
        })

    return jsonify({'series': series})


@bp.route('/predict/<city>/<int:days>')
def api_predict(city, days):
    """AQI 预测"""
    from app.prediction.models import AirQualityPredictor
    predictor = AirQualityPredictor(city=city)
    predictor.train()
    pred = predictor.predict(days=days)
    # 返回所有模型的对比指标
    model_comparison = {}
    for name, m in predictor.metrics.items():
        model_comparison[name] = {
            'rmse': m['rmse'],
            'mae': m['mae'],
            'r2': m['r2'],
            'direction_accuracy': m['direction_accuracy'],
        }
    pred['model_comparison'] = model_comparison
    return jsonify(pred)


@bp.route('/data/query')
def api_data_query():
    """数据查询（分页）"""
    city = request.args.get('city', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    level = request.args.get('level', '')
    sort = request.args.get('sort', 'date_desc')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))

    query = AirQuality.query

    if city:
        query = query.filter(AirQuality.city == city)
    if start_date:
        query = query.filter(AirQuality.date >= start_date)
    if end_date:
        query = query.filter(AirQuality.date <= end_date)
    if level:
        query = query.filter(AirQuality.quality_level == level)

    # 排序
    sort_map = {
        'date_desc': AirQuality.date.desc(),
        'date_asc': AirQuality.date.asc(),
        'aqi_desc': AirQuality.aqi.desc(),
        'aqi_asc': AirQuality.aqi.asc(),
        'pm25_desc': AirQuality.pm25.desc(),
    }
    order_col = sort_map.get(sort, AirQuality.date.desc())
    query = query.order_by(order_col)

    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()

    data = [{
        'city': r.city, 'date': str(r.date), 'hour': r.hour or 0,
        'aqi': r.aqi, 'pm25': r.pm25, 'pm10': r.pm10,
        'so2': r.so2, 'no2': r.no2, 'co': r.co, 'o3': r.o3,
        'quality_level': r.quality_level,
        'primary_pollutant': _get_primary(r)
    } for r in rows]

    # 获取所有城市列表
    cities = db.session.query(AirQuality.city).distinct().order_by(AirQuality.city).all()

    return jsonify({
        'data': data,
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page,
        'cities': [c[0] for c in cities]
    })


@bp.route('/data/export')
def api_data_export():
    """数据导出 CSV"""
    city = request.args.get('city', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    level = request.args.get('level', '')
    fmt = request.args.get('format', 'csv')

    query = db.session.query(
        AirQuality.city, AirQuality.date, AirQuality.hour,
        AirQuality.aqi, AirQuality.pm25, AirQuality.pm10,
        AirQuality.so2, AirQuality.no2, AirQuality.co, AirQuality.o3,
        AirQuality.quality_level
    )

    if city:
        query = query.filter(AirQuality.city == city)
    if start_date:
        query = query.filter(AirQuality.date >= start_date)
    if end_date:
        query = query.filter(AirQuality.date <= end_date)
    if level:
        query = query.filter(AirQuality.quality_level == level)

    query = query.order_by(AirQuality.city, AirQuality.date, AirQuality.hour)
    rows = query.limit(50000).all()

    headers = ['城市', '日期', '小时', 'AQI', 'PM2.5', 'PM10', 'SO2', 'NO2', 'CO', 'O3', '质量等级']
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([r.city, r.date, r.hour, r.aqi, r.pm25, r.pm10,
                         r.so2, r.no2, r.co, r.o3, r.quality_level])

    bom = '\ufeff'
    result = output.getvalue()
    output.close()

    return Response(
        bom + result,
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=air_quality_data.csv'}
    )


def _get_primary(row):
    """判断首要污染物"""
    if not row.aqi or row.aqi <= 50:
        return '-'
    pollutants = {'PM2.5': row.pm25, 'PM10': row.pm10, 'SO2': row.so2,
                  'NO2': row.no2, 'CO': row.co * 100 if row.co else 0, 'O3': row.o3}
    if not any(v for v in pollutants.values() if v):
        return '-'
    return max(pollutants, key=lambda k: pollutants[k] or 0)

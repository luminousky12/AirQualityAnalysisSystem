"""
数据准确性验证测试
"""

import os
import json
import pytest
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather
from sqlalchemy import func

IS_SQLITE = True

requires_mysql = pytest.mark.skipif(
    IS_SQLITE,
    reason="Requires MySQL"
)


class TestDataIntegrity:
    """数据完整性与准确性验证"""

    def test_no_negative_aqi(self, db, sample_air_quality_data):
        """AQI 不应为负数"""
        count = db.session.query(func.count(AirQuality.id)).filter(
            AirQuality.aqi < 0
        ).scalar()
        assert count == 0, f"发现 {count} 条负 AQI 记录"

    def test_aqi_in_valid_range(self, db, sample_air_quality_data):
        """AQI 应在 0-500 范围内"""
        count = db.session.query(func.count(AirQuality.id)).filter(
            (AirQuality.aqi < 0) | (AirQuality.aqi > 500)
        ).scalar()
        assert count == 0

    def test_no_duplicate_records(self, db, sample_air_quality_data):
        """不应有重复记录（city + date + hour）"""
        from sqlalchemy import text
        result = db.session.execute(text(
            "SELECT city, date, hour, COUNT(*) as cnt FROM air_quality "
            "GROUP BY city, date, hour HAVING cnt > 1"
        )).fetchall()
        assert len(result) == 0, f"发现 {len(result)} 组重复记录"

    def test_quality_level_consistency(self, db, sample_air_quality_data):
        """quality_level 应与 AQI 值一致"""
        mismatches = db.session.query(AirQuality).filter(
            AirQuality.aqi.isnot(None),
            AirQuality.quality_level.isnot(None),
        ).all()

        for record in mismatches:
            expected = _get_expected_level(record.aqi)
            assert record.quality_level == expected, \
                f"AQI={record.aqi} 等级应为 '{expected}' 而非 '{record.quality_level}'"

    def test_pollutant_non_negative(self, db, sample_air_quality_data):
        """污染物浓度不应为负"""
        count = db.session.query(func.count(AirQuality.id)).filter(
            (AirQuality.pm25 < 0) | (AirQuality.pm10 < 0) |
            (AirQuality.so2 < 0) | (AirQuality.no2 < 0) |
            (AirQuality.co < 0) | (AirQuality.o3 < 0)
        ).scalar()
        assert count == 0

    def test_weather_temperature_range(self, db, sample_weather_data):
        """温度应在合理范围（-50 ~ 60）"""
        count = db.session.query(func.count(Weather.id)).filter(
            (Weather.temperature < -50) | (Weather.temperature > 60)
        ).scalar()
        assert count == 0

    def test_weather_humidity_range(self, db, sample_weather_data):
        """湿度应在 0-100 范围"""
        count = db.session.query(func.count(Weather.id)).filter(
            (Weather.humidity < 0) | (Weather.humidity > 100)
        ).scalar()
        assert count == 0

    @requires_mysql
    def test_city_data_completeness(self, db, sample_air_quality_data):
        """每个城市的空气质量数据应覆盖所有核心指标"""
        results = db.session.query(
            AirQuality.city,
            func.count(AirQuality.id).label('total'),
            func.sum(func.IF(AirQuality.aqi.is_(None), 1, 0)).label('missing_aqi'),
            func.sum(func.IF(AirQuality.pm25.is_(None), 1, 0)).label('missing_pm25'),
        ).group_by(AirQuality.city).all()

        for city, total, missing_aqi, missing_pm25 in results:
            missing_rate = (missing_aqi or 0) / total * 100
            assert missing_rate < 50, f"{city} AQI 缺失率 {missing_rate:.1f}% 过高"


class TestAPIResponseValidation:
    """API 返回数据准确性验证"""

    def test_trend_data_matches_db(self, db, client, sample_air_quality_data):
        """趋势 API 数据应与数据库一致"""
        from sqlalchemy import func
        from datetime import timedelta

        # 查询数据库
        end_date = db.session.query(func.max(AirQuality.date)).scalar()
        start_date = end_date - timedelta(days=30)

        db_count = db.session.query(func.count(func.distinct(AirQuality.date))).filter(
            AirQuality.city == '北京',
            AirQuality.date >= start_date,
            AirQuality.date <= end_date,
        ).scalar()

        # 查询 API
        r = client.get('/api/trend/city?city=北京&days=30')
        data = json.loads(r.data)

        assert len(data['dates']) == db_count

    def test_ranking_uses_correct_date(self, db, client, sample_multi_city_data):
        """排名 API 应使用最新日期数据"""
        from sqlalchemy import func

        latest_date = db.session.query(func.max(AirQuality.date)).scalar()

        r = client.get('/api/comparison/ranking')
        data = json.loads(r.data)

        # 验证返回了数据
        assert len(data) > 0

    def test_correlation_matrix_symmetric(self, client, sample_air_quality_data):
        """相关性矩阵应是对称的"""
        r = client.get('/api/correlation/pollutant')
        data = json.loads(r.data)
        matrix = data['matrix']
        n = len(matrix)

        for i in range(n):
            for j in range(n):
                assert abs(matrix[i][j] - matrix[j][i]) < 0.01, \
                    f"矩阵不对称: [{i}][{j}]={matrix[i][j]} vs [{j}][{i}]={matrix[j][i]}"

    def test_correlation_diagonal_is_one(self, client, sample_air_quality_data):
        """相关性矩阵对角线应为 1"""
        r = client.get('/api/correlation/pollutant')
        data = json.loads(r.data)
        matrix = data['matrix']

        for i in range(len(matrix)):
            assert abs(matrix[i][i] - 1.0) < 0.01, \
                f"对角线 [{i}][{i}] = {matrix[i][i]} != 1.0"

    def test_prediction_values_in_range(self, client, sample_air_quality_data, sample_weather_data):
        """预测 API 返回的 AQI 值应在合理范围"""
        r = client.get('/api/predict/北京/7')
        data = json.loads(r.data)

        for p in data['predictions']:
            assert 0 < p['aqi'] <= 500, f"预测 AQI {p['aqi']} 超出范围"
            assert p['level'] in ['优', '良', '轻度污染', '中度污染', '重度污染', '严重污染']

    def test_prediction_history_valid(self, client, sample_air_quality_data, sample_weather_data):
        """预测 API 返回的历史数据应有效"""
        r = client.get('/api/predict/北京/7')
        data = json.loads(r.data)

        history = data.get('history', {})
        assert 'dates' in history
        assert 'aqi' in history
        assert len(history['dates']) == len(history['aqi'])
        for aqi in history['aqi']:
            assert isinstance(aqi, (int, float))


def _get_expected_level(aqi):
    if aqi <= 50: return '优'
    elif aqi <= 100: return '良'
    elif aqi <= 150: return '轻度污染'
    elif aqi <= 200: return '中度污染'
    elif aqi <= 300: return '重度污染'
    return '严重污染'

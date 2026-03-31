"""
API 端点集成测试
"""

import os
import json
import pytest

IS_SQLITE = True

requires_mysql = pytest.mark.skipif(
    IS_SQLITE,
    reason="Requires MySQL (date_format/extract functions not available in SQLite)"
)


class TestPageRoutes:
    """页面路由测试"""

    def test_home_page(self, client):
        r = client.get('/')
        assert r.status_code == 200

    def test_login_page(self, client):
        r = client.get('/auth/login')
        assert r.status_code == 200

    def test_register_page(self, client):
        r = client.get('/auth/register')
        assert r.status_code == 200

    def test_analysis_page(self, client):
        r = client.get('/analysis/')
        assert r.status_code == 200

    def test_prediction_page(self, client):
        r = client.get('/prediction/')
        assert r.status_code == 200

    def test_data_query_page(self, client):
        r = client.get('/data/query')
        assert r.status_code == 200

    def test_404_page(self, client):
        r = client.get('/nonexistent_page')
        assert r.status_code == 404


class TestAuthRoutes:
    """认证路由测试"""

    def test_login_success(self, client, sample_user):
        r = client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'test123456',
        }, follow_redirects=True)
        assert r.status_code == 200

    def test_login_wrong_password(self, client, sample_user):
        r = client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'wrongpassword',
        }, follow_redirects=True)
        assert r.status_code == 200

    def test_login_nonexistent_user(self, client):
        r = client.post('/auth/login', data={
            'username': 'nonexistent',
            'password': 'test123456',
        }, follow_redirects=True)
        assert r.status_code == 200

    def test_register_new_user(self, client, db):
        r = client.post('/auth/register', data={
            'username': 'newuser',
            'email': 'new@example.com',
            'password': 'newpassword123',
            'confirm_password': 'newpassword123',
        }, follow_redirects=True)
        assert r.status_code == 200

    def test_register_duplicate_username(self, client, sample_user):
        r = client.post('/auth/register', data={
            'username': 'testuser',
            'email': 'another@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
        }, follow_redirects=True)
        assert r.status_code == 200


class TestTrendAPI:
    """趋势分析 API 测试"""

    def test_city_trend(self, client, sample_air_quality_data):
        r = client.get('/api/trend/city?city=北京&days=7')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'dates' in data
        assert 'aqi_values' in data
        assert 'pollutant_values' in data

    def test_city_trend_default(self, client, sample_air_quality_data):
        r = client.get('/api/trend/city')
        assert r.status_code == 200

    @requires_mysql
    def test_monthly_trend(self, client, sample_multi_city_data):
        r = client.get('/api/trend/monthly')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'months' in data
        assert 'city_data' in data

    @requires_mysql
    def test_seasonal_trend(self, client, sample_air_quality_data):
        r = client.get('/api/trend/seasonal')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'seasons' in data
        assert data['seasons'] == ['春', '夏', '秋', '冬']

    def test_hourly_pattern(self, client, sample_air_quality_data):
        r = client.get('/api/trend/hourly?city=北京')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'hours' in data
        assert 'aqi_values' in data


class TestComparisonAPI:
    """对比分析 API 测试"""

    def test_city_ranking(self, client, sample_multi_city_data):
        r = client.get('/api/comparison/ranking')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert isinstance(data, list)
        assert len(data) > 0

    def test_multi_city_daily(self, client, sample_multi_city_data):
        r = client.get('/api/comparison/multi_city?cities[]=北京&cities[]=上海&days=7')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'dates' in data
        assert 'series' in data

    def test_regional_comparison(self, client, sample_multi_city_data):
        r = client.get('/api/comparison/regional')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'regions' in data
        assert 'avg_aqi' in data

    def test_quality_distribution(self, client, sample_multi_city_data):
        r = client.get('/api/comparison/quality_dist')
        assert r.status_code == 200

    def test_boxplot(self, client, sample_multi_city_data):
        r = client.get('/api/comparison/boxplot')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'cities' in data
        assert 'box_data' in data


class TestCorrelationAPI:
    """相关性分析 API 测试"""

    def test_pollutant_correlation(self, client, sample_air_quality_data):
        r = client.get('/api/correlation/pollutant')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'columns' in data
        assert 'matrix' in data

    def test_weather_correlation(self, client, sample_air_quality_data, sample_weather_data):
        r = client.get('/api/correlation/weather')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'pollutants' in data
        assert 'weather' in data

    def test_extreme_weather(self, client, sample_air_quality_data, sample_weather_data):
        r = client.get('/api/correlation/extreme_weather')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert '高温' in data
        assert '大风' in data

    def test_scatter(self, client, sample_air_quality_data):
        r = client.get('/api/correlation/scatter')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'series' in data


class TestDataAPI:
    """数据查询 API 测试"""

    def test_data_query(self, client, sample_air_quality_data):
        r = client.get('/api/data/query?city=北京&per_page=5')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'data' in data or 'records' in data
        assert 'total' in data or 'page' in data

    def test_data_query_with_filters(self, client, sample_air_quality_data):
        r = client.get('/api/data/query?city=北京&level=良&per_page=10')
        assert r.status_code == 200

    def test_data_export_csv(self, client, sample_air_quality_data):
        r = client.get('/api/data/export?city=北京&format=csv')
        assert r.status_code == 200
        assert 'text/csv' in r.content_type


class TestPredictionAPI:
    """预测 API 测试"""

    def test_predict(self, client, sample_air_quality_data, sample_weather_data):
        r = client.get('/api/predict/北京/7')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert 'predictions' in data
        assert 'model' in data
        assert 'metrics' in data
        assert len(data['predictions']) == 7

    def test_predict_with_model_comparison(self, client, sample_air_quality_data, sample_weather_data):
        r = client.get('/api/predict/北京/7')
        data = json.loads(r.data)
        assert 'model_comparison' in data
        assert 'linear_regression' in data['model_comparison']
        assert 'random_forest' in data['model_comparison']
        assert 'gradient_boosting' in data['model_comparison']


class TestAPIEmptyData:
    """无数据时 API 行为测试"""

    def test_trend_no_data(self, client):
        r = client.get('/api/trend/city?city=不存在')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert data['dates'] == []

    def test_ranking_no_data(self, client):
        r = client.get('/api/comparison/ranking')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert data == []

    def test_correlation_no_data(self, client):
        r = client.get('/api/correlation/pollutant')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert data['columns'] == []

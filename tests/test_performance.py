"""
性能测试
验证页面响应时间和 API 性能
"""

import json
import time
import pytest

IS_SQLITE = True

requires_mysql = pytest.mark.skipif(
    IS_SQLITE,
    reason="Requires MySQL"
)


class TestAPIPerformance:
    """API 性能测试（响应时间 < 3 秒）"""

    @pytest.fixture(autouse=True)
    def setup_data(self, app, db, sample_multi_city_data, sample_weather_data):
        self.client = app.test_client()

    def _measure_time(self, url, max_seconds=3.0):
        """测量 API 响应时间"""
        start = time.time()
        r = self.client.get(url)
        elapsed = time.time() - start
        assert r.status_code == 200, f"API {url} returned {r.status_code}"
        assert elapsed < max_seconds, f"API {url} took {elapsed:.2f}s (limit {max_seconds}s)"
        return elapsed

    def test_trend_api_performance(self):
        self._measure_time('/api/trend/city?city=北京&days=180')

    @requires_mysql
    def test_monthly_trend_performance(self):
        self._measure_time('/api/trend/monthly')

    @requires_mysql
    def test_seasonal_trend_performance(self):
        self._measure_time('/api/trend/seasonal')

    def test_hourly_pattern_performance(self):
        self._measure_time('/api/trend/hourly?city=北京')

    def test_ranking_performance(self):
        self._measure_time('/api/comparison/ranking')

    def test_regional_performance(self):
        self._measure_time('/api/comparison/regional')

    def test_boxplot_performance(self):
        self._measure_time('/api/comparison/boxplot')

    def test_correlation_performance(self):
        self._measure_time('/api/correlation/pollutant')

    def test_weather_correlation_performance(self):
        self._measure_time('/api/correlation/weather')

    def test_extreme_weather_performance(self):
        self._measure_time('/api/correlation/extreme_weather')

    def test_data_query_performance(self):
        self._measure_time('/api/data/query?city=北京&per_page=20')

    def test_data_export_performance(self):
        self._measure_time('/api/data/export?city=北京&format=csv', max_seconds=5.0)


class TestPagePerformance:
    """页面渲染性能测试"""

    @pytest.fixture(autouse=True)
    def setup_client(self, client):
        self.client = client

    def _measure_page_time(self, url, max_seconds=3.0):
        start = time.time()
        r = self.client.get(url)
        elapsed = time.time() - start
        assert r.status_code == 200
        assert elapsed < max_seconds, f"Page {url} took {elapsed:.2f}s"
        return elapsed

    def test_home_page_performance(self):
        self._measure_page_time('/')

    def test_analysis_page_performance(self):
        self._measure_page_time('/analysis/')

    def test_prediction_page_performance(self):
        self._measure_page_time('/prediction/')

    def test_data_query_page_performance(self):
        self._measure_page_time('/data/query')

"""
数据分析模块单元测试
"""

import os
import pytest
from app.analysis.trend import get_city_trend, get_hourly_pattern
from app.analysis.comparison import get_city_ranking, get_regional_comparison, get_quality_distribution
from app.analysis.correlation import get_pollutant_correlation, get_pollutant_weather_correlation, get_extreme_weather_analysis

# 检测是否使用 SQLite（不支持 MySQL 特有函数）
# TestingConfig 使用 sqlite:///:memory:，所以始终为 True
IS_SQLITE = True


# 月度趋势和季节分析使用了 MySQL 的 date_format/extract，SQLite 不支持
requires_mysql = pytest.mark.skipif(
    IS_SQLITE,
    reason="Requires MySQL (date_format/extract functions not available in SQLite)"
)


class TestTrendAnalysis:
    """趋势分析测试"""

    def test_get_city_trend(self, db, sample_air_quality_data):
        result = get_city_trend('北京', days=30)
        assert 'dates' in result
        assert 'aqi_values' in result
        assert 'pollutant_values' in result
        assert isinstance(result['dates'], list)
        assert isinstance(result['aqi_values'], list)
        assert len(result['dates']) > 0
        # 污染物值应为数字
        assert all(isinstance(v, (int, float)) for v in result['aqi_values'])

    def test_get_city_trend_nonexistent_city(self, db, sample_air_quality_data):
        result = get_city_trend('不存在的城市', days=30)
        assert result['dates'] == []
        assert result['aqi_values'] == []

    @requires_mysql
    def test_get_monthly_trend_all_cities(self, db, sample_multi_city_data):
        result = get_monthly_trend()
        assert 'months' in result
        assert 'city_data' in result
        assert isinstance(result['city_data'], dict)

    @requires_mysql
    def test_get_monthly_trend_single_city(self, db, sample_multi_city_data):
        result = get_monthly_trend(city='北京')
        assert 'city_data' in result

    @requires_mysql
    def test_get_seasonal_analysis(self, db, sample_air_quality_data):
        result = get_seasonal_analysis()
        assert 'seasons' in result
        assert result['seasons'] == ['春', '夏', '秋', '冬']
        assert 'city_data' in result

    def test_get_hourly_pattern(self, db, sample_air_quality_data):
        result = get_hourly_pattern('北京')
        assert 'hours' in result
        assert 'aqi_values' in result
        assert len(result['hours']) > 0
        # 24小时数据
        assert len(result['hours']) == 24

    def test_get_hourly_pattern_empty(self, db):
        result = get_hourly_pattern('不存在的城市')
        assert result['hours'] == []
        assert result['aqi_values'] == []


class TestComparisonAnalysis:
    """对比分析测试"""

    def test_get_city_ranking(self, db, sample_multi_city_data):
        result = get_city_ranking()
        assert isinstance(result, list)
        assert len(result) > 0
        # 每个元素应有 city, aqi, quality_level
        for item in result:
            assert 'city' in item
            assert 'aqi' in item
            assert 'quality_level' in item
        # 应按 AQI 降序排列
        if len(result) > 1:
            assert result[0]['aqi'] >= result[-1]['aqi']

    def test_get_city_ranking_empty(self, db):
        result = get_city_ranking()
        assert result == []

    def test_get_regional_comparison(self, db, sample_multi_city_data):
        result = get_regional_comparison()
        assert 'regions' in result
        assert 'avg_aqi' in result
        assert 'city_count' in result

    def test_get_regional_comparison_empty(self, db):
        result = get_regional_comparison()
        assert result['regions'] == []
        assert result['avg_aqi'] == []

    def test_get_quality_distribution(self, db, sample_multi_city_data):
        result = get_quality_distribution()
        assert 'cities' in result
        assert 'levels' in result
        # 应包含标准等级
        if result['levels']:
            assert '优' in result['levels'] or '良' in result['levels']


class TestCorrelationAnalysis:
    """相关性分析测试"""

    def test_get_pollutant_correlation(self, db, sample_air_quality_data):
        result = get_pollutant_correlation('北京')
        assert 'columns' in result
        assert 'matrix' in result
        # 矩阵应为方阵
        if result['matrix']:
            n = len(result['columns'])
            assert len(result['matrix']) == n
            assert all(len(row) == n for row in result['matrix'])
            # 对角线应为 1.0
            for i in range(n):
                assert abs(result['matrix'][i][i] - 1.0) < 0.01

    def test_get_pollutant_correlation_empty(self, db):
        result = get_pollutant_correlation('不存在的城市')
        assert result['columns'] == []
        assert result['matrix'] == []

    def test_get_pollutant_weather_correlation(self, db, sample_air_quality_data, sample_weather_data):
        result = get_pollutant_weather_correlation('北京')
        assert 'pollutants' in result
        assert 'weather' in result
        assert 'matrix' in result

    def test_get_extreme_weather_analysis(self, db, sample_air_quality_data, sample_weather_data):
        result = get_extreme_weather_analysis()
        assert isinstance(result, dict)
        # 应包含各类极端天气分析
        expected_keys = ['高温', '常温', '大风', '无风', '高湿度', '低湿度', '有降水', '无降水']
        for key in expected_keys:
            assert key in result, f"Missing key: {key}"
            assert 'avg_aqi' in result[key]

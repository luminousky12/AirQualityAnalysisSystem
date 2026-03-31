"""
预测模型单元测试
"""

import numpy as np
import pandas as pd
import pytest

from app.prediction.models import AirQualityPredictor, _aqi_level


class TestAQILevel:
    """AQI 等级划分测试"""

    def test_aqi_levels(self):
        assert _aqi_level(0) == '优'
        assert _aqi_level(50) == '优'
        assert _aqi_level(51) == '良'
        assert _aqi_level(100) == '良'
        assert _aqi_level(101) == '轻度污染'
        assert _aqi_level(150) == '轻度污染'
        assert _aqi_level(151) == '中度污染'
        assert _aqi_level(200) == '中度污染'
        assert _aqi_level(201) == '重度污染'
        assert _aqi_level(300) == '重度污染'
        assert _aqi_level(301) == '严重污染'
        assert _aqi_level(500) == '严重污染'


class TestAirQualityPredictor:
    """预测器测试"""

    def test_train_with_data(self, db, sample_air_quality_data, sample_weather_data):
        predictor = AirQualityPredictor(city='北京')
        metrics = predictor.train()
        assert isinstance(metrics, dict)
        # 至少应有 3 个模型
        assert len(metrics) >= 3
        # 每个模型应有评估指标
        for name, m in metrics.items():
            assert 'rmse' in m
            assert 'mae' in m
            assert 'r2' in m
            assert 'direction_accuracy' in m
            assert m['rmse'] >= 0
            assert m['mae'] >= 0

    def test_train_no_data(self, db):
        predictor = AirQualityPredictor(city='不存在的城市')
        metrics = predictor.train()
        assert metrics == {}

    def test_train_insufficient_data(self, db):
        """数据不足时返回空"""
        from app.models.air_quality import AirQuality
        from datetime import date
        # 只插入 5 条数据（不足 30 条）
        for i in range(5):
            record = AirQuality(
                city='测试', date=date(2024, 7, i + 1), hour=12,
                aqi=100, pm25=50, pm10=80, so2=10, no2=30, co=1.5, o3=60,
            )
            db.session.add(record)
        db.session.commit()

        predictor = AirQualityPredictor(city='测试')
        metrics = predictor.train()
        assert metrics == {}

    def test_predict_after_train(self, db, sample_air_quality_data, sample_weather_data):
        predictor = AirQualityPredictor(city='北京')
        predictor.train()
        result = predictor.predict(days=7)
        assert 'predictions' in result
        assert 'history' in result
        assert 'city' in result
        assert 'model' in result
        assert len(result['predictions']) == 7
        # 每个预测应有 date, aqi, level
        for p in result['predictions']:
            assert 'date' in p
            assert 'aqi' in p
            assert 'level' in p
            assert 0 < p['aqi'] <= 500

    def test_predict_without_train(self, db):
        predictor = AirQualityPredictor(city='北京')
        result = predictor.predict()
        assert 'error' in result

    def test_predict_specific_model(self, db, sample_air_quality_data, sample_weather_data):
        predictor = AirQualityPredictor(city='北京')
        predictor.train()
        result = predictor.predict(model_name='gradient_boosting', days=3)
        assert result['model'] == 'gradient_boosting'
        assert len(result['predictions']) == 3

    def test_predict_values_in_range(self, db, sample_air_quality_data, sample_weather_data):
        """预测值应在合理范围内"""
        predictor = AirQualityPredictor(city='北京')
        predictor.train()
        result = predictor.predict(days=14)
        for p in result['predictions']:
            assert 5 <= p['aqi'] <= 500

    def test_predict_smooth_transition(self, db, sample_air_quality_data, sample_weather_data):
        """相邻预测值不应剧烈跳变（阻尼效应）"""
        predictor = AirQualityPredictor(city='北京')
        predictor.train()
        result = predictor.predict(days=14)
        for i in range(1, len(result['predictions'])):
            diff = abs(result['predictions'][i]['aqi'] - result['predictions'][i - 1]['aqi'])
            assert diff < 200, f"Day {i}: jump of {diff} too large"

    def test_cross_validate(self, db, sample_air_quality_data, sample_weather_data):
        predictor = AirQualityPredictor(city='北京')
        metrics = predictor.train()
        if not metrics:
            pytest.skip("Not enough data to train models")
        result = predictor.cross_validate(n_splits=2)
        # 可能因数据不足返回 error
        if isinstance(result, dict) and 'error' in result:
            pytest.skip(result['error'])
        assert isinstance(result, dict)
        for name, cv_result in result.items():
            assert 'avg_rmse' in cv_result
            assert 'avg_direction_accuracy' in cv_result
            assert 'folds' in cv_result

    def test_get_model_comparison(self, db, sample_air_quality_data, sample_weather_data):
        predictor = AirQualityPredictor(city='北京')
        predictor.train()
        comparison = predictor.get_model_comparison()
        assert isinstance(comparison, dict)
        assert 'linear_regression' in comparison
        assert 'random_forest' in comparison
        assert 'gradient_boosting' in comparison

    def test_feature_engineering(self, db, sample_air_quality_data, sample_weather_data):
        """特征工程应生成预期的特征列"""
        predictor = AirQualityPredictor(city='北京')
        predictor.train()
        # 应包含核心特征
        expected_features = ['pm25', 'aqi_lag1', 'aqi_7d_mean', 'month']
        for feat in expected_features:
            assert feat in predictor.feature_cols, f"Missing feature: {feat}"

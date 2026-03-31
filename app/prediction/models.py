"""
预测模型模块
- 多元线性回归
- 随机森林回归
- 梯度提升回归
- 特征工程、模型训练、交叉验证评估
"""

import logging
import numpy as np
import pandas as pd
from datetime import timedelta

from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather

logger = logging.getLogger(__name__)


class AirQualityPredictor:
    """空气质量预测器"""

    def __init__(self, city: str = '北京'):
        self.city = city
        self.models = {}
        self.scaler = StandardScaler()
        self.feature_cols = []
        self.metrics = {}
        self.cv_scores = {}

    def _load_training_data(self) -> pd.DataFrame:
        """加载训练数据（空气质量 + 气象）"""
        # 空气质量：每天取 12:00
        aq_rows = db.session.query(
            AirQuality.date,
            AirQuality.aqi, AirQuality.pm25, AirQuality.pm10,
            AirQuality.so2, AirQuality.no2, AirQuality.co, AirQuality.o3,
        ).filter(
            AirQuality.city == self.city,
            AirQuality.hour == 12,
        ).order_by(AirQuality.date).all()

        if not aq_rows:
            return pd.DataFrame()

        aq_df = pd.DataFrame(aq_rows, columns=[
            'date', 'aqi', 'pm25', 'pm10', 'so2', 'no2', 'co', 'o3'
        ])

        # 气象数据
        w_rows = db.session.query(
            Weather.date,
            Weather.temperature, Weather.humidity,
            Weather.wind_speed, Weather.precipitation,
        ).filter(Weather.city == self.city).all()

        if not w_rows:
            return aq_df

        w_df = pd.DataFrame(w_rows, columns=[
            'date', 'temperature', 'humidity', 'wind_speed', 'precipitation'
        ])

        # 合并
        df = pd.merge(aq_df, w_df, on='date', how='inner')
        return df

    def _create_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        特征工程
        - 滞后特征（前 1~3 天的 AQI 和污染物值）
        - 滚动统计（3天/7天/14天 均值、标准差）
        - 差分特征（AQI 日变化量）
        - 时间特征（月份、星期几、是否周末）
        - 交互特征（温度×湿度、风速×PM2.5）
        """
        df = df.copy()
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date').reset_index(drop=True)

        # 滞后特征
        for lag in [1, 2, 3]:
            df[f'aqi_lag{lag}'] = df['aqi'].shift(lag)
            df[f'pm25_lag{lag}'] = df['pm25'].shift(lag)
            df[f'temp_lag{lag}'] = df['temperature'].shift(lag)

        # AQI 差分特征
        df['aqi_diff1'] = df['aqi'].diff(1)
        df['aqi_diff2'] = df['aqi'].diff(2)

        # 滚动统计（多窗口）
        for window in [3, 7, 14]:
            df[f'aqi_{window}d_mean'] = df['aqi'].rolling(window=window, min_periods=1).mean()
            if window <= 7:
                df[f'aqi_{window}d_std'] = df['aqi'].rolling(window=window, min_periods=1).std()
        df['pm25_7d_mean'] = df['pm25'].rolling(window=7, min_periods=1).mean()
        df['pm25_14d_mean'] = df['pm25'].rolling(window=14, min_periods=1).mean()

        # 时间特征
        df['month'] = df['date'].dt.month
        df['dayofweek'] = df['date'].dt.dayofweek
        df['dayofyear'] = df['date'].dt.dayofyear
        df['is_weekend'] = (df['dayofweek'] >= 5).astype(int)

        # 交互特征
        df['temp_humidity'] = df['temperature'] * df['humidity']
        df['wind_pm25'] = df['wind_speed'] * df['pm25']

        return df

    def _evaluate(self, y_true, y_pred, model_name: str) -> dict:
        """统一评估指标计算"""
        rmse = np.sqrt(mean_squared_error(y_true, y_pred))
        mae = mean_absolute_error(y_true, y_pred)
        r2 = r2_score(y_true, y_pred)

        # 方向准确率：预测涨跌方向
        if len(y_true) > 1:
            actual_diff = np.diff(y_true)
            pred_diff = np.diff(y_pred)
            direction_acc = np.mean((actual_diff * pred_diff) > 0) * 100
        else:
            direction_acc = 0

        return {
            'rmse': round(rmse, 2),
            'mae': round(mae, 2),
            'r2': round(r2, 4),
            'direction_accuracy': round(direction_acc, 1),
        }

    def train(self, test_size: float = 0.2) -> dict:
        """
        训练所有模型（含交叉验证）

        Returns:
            dict: 各模型的评估指标
        """
        logger.info(f"开始训练 {self.city} 的预测模型...")

        df = self._load_training_data()
        if df.empty or len(df) < 20:
            logger.warning(f"{self.city} 数据不足，无法训练")
            return {}

        # 特征工程
        df = self._create_features(df)

        # 定义特征列（扩展版）
        self.feature_cols = [
            'pm25', 'pm10', 'so2', 'no2', 'co', 'o3',
            'temperature', 'humidity', 'wind_speed', 'precipitation',
            'aqi_lag1', 'aqi_lag2', 'aqi_lag3',
            'pm25_lag1', 'pm25_lag2',
            'temp_lag1',
            'aqi_diff1', 'aqi_diff2',
            'aqi_3d_mean', 'aqi_7d_mean', 'aqi_14d_mean',
            'aqi_3d_std', 'aqi_7d_std',
            'pm25_7d_mean', 'pm25_14d_mean',
            'month', 'dayofweek', 'dayofyear', 'is_weekend',
            'temp_humidity', 'wind_pm25',
        ]

        available_features = [c for c in self.feature_cols if c in df.columns]
        self.feature_cols = available_features

        # 去除 NaN 行
        df = df.dropna(subset=available_features + ['aqi'])

        if len(df) < 15:
            logger.warning(f"有效数据不足: {len(df)}")
            return {}

        X = df[available_features].values
        y = df['aqi'].values

        # 划分训练集/测试集（按时间顺序，不用 shuffle）
        split_idx = int(len(X) * (1 - test_size))
        X_train, X_test = X[:split_idx], X[split_idx:]
        y_train, y_test = y[:split_idx], y[split_idx:]

        # 标准化
        self.scaler.fit(X_train)
        X_train_scaled = self.scaler.transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        # 时间序列交叉验证（5 折）
        tscv = TimeSeriesSplit(n_splits=min(5, max(2, len(X_train) // 30)))

        # 训练模型（优化后的超参数）
        models_config = {
            'linear_regression': Ridge(alpha=1.0),
            'random_forest': RandomForestRegressor(
                n_estimators=200, max_depth=12, min_samples_split=5,
                min_samples_leaf=2, random_state=42, n_jobs=-1,
            ),
            'gradient_boosting': GradientBoostingRegressor(
                n_estimators=200, max_depth=4, learning_rate=0.05,
                subsample=0.8, min_samples_split=5, random_state=42,
            ),
        }

        self.metrics = {}
        self.cv_scores = {}

        for name, model in models_config.items():
            logger.info(f"  训练 {name}...")

            # 交叉验证评估
            try:
                cv_rmse = -cross_val_score(model, X_train_scaled, y_train,
                                           cv=tscv, scoring='neg_root_mean_squared_error')
                cv_r2 = cross_val_score(model, X_train_scaled, y_train,
                                        cv=tscv, scoring='r2')
                self.cv_scores[name] = {
                    'cv_rmse_mean': round(cv_rmse.mean(), 2),
                    'cv_rmse_std': round(cv_rmse.std(), 2),
                    'cv_r2_mean': round(cv_r2.mean(), 4),
                }
                logger.info(f"    CV RMSE: {cv_rmse.mean():.1f} ± {cv_rmse.std():.1f}, CV R²: {cv_r2.mean():.3f}")
            except Exception as e:
                logger.warning(f"    交叉验证失败: {e}")

            # 在完整训练集上训练
            model.fit(X_train_scaled, y_train)
            self.models[name] = model

            # 测试集评估
            y_pred = model.predict(X_test_scaled)
            metrics = self._evaluate(y_test, y_pred, name)
            metrics['test_size'] = len(y_test)
            self.metrics[name] = metrics

            logger.info(f"    {name}: RMSE={metrics['rmse']}, MAE={metrics['mae']}, "
                       f"R²={metrics['r2']}, 方向准确率={metrics['direction_accuracy']}%")

        # 找出最佳模型
        best = max(self.metrics.items(), key=lambda x: x[1].get('direction_accuracy', 0))
        logger.info(f"最佳模型: {best[0]}, 方向准确率: {best[1]['direction_accuracy']}%")

        return self.metrics

    def cross_validate(self, n_splits: int = 5) -> dict:
        """
        执行时间序列交叉验证并返回详细结果

        Returns:
            dict: 交叉验证结果
        """
        df = self._load_training_data()
        if df.empty or len(df) < 50:
            return {'error': '数据不足，无法执行交叉验证'}

        df = self._create_features(df)
        available_features = [c for c in self.feature_cols if c in df.columns]
        df = df.dropna(subset=available_features + ['aqi'])

        if len(df) < 50:
            return {'error': '有效数据不足'}

        X = df[available_features].values
        y = df['aqi'].values

        self.scaler.fit(X)
        X_scaled = self.scaler.transform(X)

        tscv = TimeSeriesSplit(n_splits=n_splits)
        results = {}

        for name, model in self.models.items():
            fold_metrics = []
            for fold, (train_idx, test_idx) in enumerate(tscv.split(X_scaled)):
                X_tr, X_te = X_scaled[train_idx], X_scaled[test_idx]
                y_tr, y_te = y[train_idx], y[test_idx]

                model.fit(X_tr, y_tr)
                y_pred = model.predict(X_te)
                metrics = self._evaluate(y_te, y_pred, name)
                fold_metrics.append(metrics)

            results[name] = {
                'folds': fold_metrics,
                'avg_rmse': round(np.mean([f['rmse'] for f in fold_metrics]), 2),
                'avg_mae': round(np.mean([f['mae'] for f in fold_metrics]), 2),
                'avg_r2': round(np.mean([f['r2'] for f in fold_metrics]), 4),
                'avg_direction_accuracy': round(np.mean([f['direction_accuracy'] for f in fold_metrics]), 1),
            }

        return results

    def predict(self, model_name: str = None, days: int = 7) -> dict:
        """
        使用最佳模型预测未来 N 天 AQI
        使用滚动预测方式，每天用历史窗口预测下一步

        Returns:
            dict: {dates: [], predictions: [], model: name}
        """
        if not self.models:
            return {'error': '请先训练模型'}

        if model_name is None:
            model_name = max(self.metrics.items(), key=lambda x: x[1].get('direction_accuracy', 0))[0]

        model = self.models[model_name]

        # 获取全部历史数据
        df = self._load_training_data()
        if df.empty:
            return {'error': '无历史数据'}

        df = self._create_features(df)
        predictions = []
        current_date = pd.to_datetime(df['date'].max())

        # 取最近 30 天历史数据用于对比
        history_dates = df['date'].dt.strftime('%Y-%m-%d').tolist()[-30:]
        history_aqi = [round(v) for v in df['aqi'].tolist()[-30:]]

        # 滚动预测：每预测一天后，将预测值追加到历史中
        for i in range(1, days + 1):
            # 重新计算特征（使用最新数据，包括之前的预测值）
            feat_row = df.iloc[-1:][self.feature_cols].values.copy()

            # 用前一天的 AQI 作为 lag 特征的更新
            if len(predictions) > 0:
                last_pred_aqi = predictions[-1]['aqi']
                # 更新滞后特征
                for lag in [1, 2, 3]:
                    col = f'aqi_lag{lag}'
                    if col in self.feature_cols:
                        idx = self.feature_cols.index(col)
                        if lag == 1 and len(predictions) >= 1:
                            feat_row[0, idx] = last_pred_aqi
                        elif lag == 2 and len(predictions) >= 2:
                            feat_row[0, idx] = predictions[-2]['aqi']
                        elif lag == 3 and len(predictions) >= 3:
                            feat_row[0, idx] = predictions[-3]['aqi']

            # 更新滚动统计
            recent_aqis = [r['aqi'] for r in predictions[-7:]] + [df['aqi'].iloc[-1]]
            if 'aqi_7d_mean' in self.feature_cols:
                idx = self.feature_cols.index('aqi_7d_mean')
                feat_row[0, idx] = np.mean(recent_aqis)
            if 'aqi_7d_std' in self.feature_cols:
                idx = self.feature_cols.index('aqi_7d_std')
                feat_row[0, idx] = np.std(recent_aqis) if len(recent_aqis) > 1 else 0

            # 更新日期特征
            next_date = current_date + timedelta(days=i)
            if 'month' in self.feature_cols:
                feat_row[0, self.feature_cols.index('month')] = next_date.month
            if 'dayofweek' in self.feature_cols:
                feat_row[0, self.feature_cols.index('dayofweek')] = next_date.dayofweek
            if 'dayofyear' in self.feature_cols:
                feat_row[0, self.feature_cols.index('dayofyear')] = next_date.dayofyear
            if 'is_weekend' in self.feature_cols:
                feat_row[0, self.feature_cols.index('is_weekend')] = int(next_date.dayofweek >= 5)

            feat_scaled = self.scaler.transform(feat_row)
            pred = model.predict(feat_scaled)[0]
            pred = max(5, min(500, round(pred)))

            # 平滑预测值（防止多步预测发散）
            if predictions:
                prev = predictions[-1]['aqi']
                # 混合 60% 模型预测 + 40% 前一天预测（阻尼效应）
                pred = round(0.6 * pred + 0.4 * prev)

            predictions.append({
                'date': next_date.strftime('%Y-%m-%d'),
                'aqi': pred,
                'level': _aqi_level(pred),
            })

        return {
            'city': self.city,
            'model': model_name,
            'metrics': self.metrics.get(model_name, {}),
            'predictions': predictions,
            'history': {'dates': history_dates, 'aqi': history_aqi},
        }

    def get_model_comparison(self) -> dict:
        """获取模型对比结果"""
        result = {}
        for name, m in self.metrics.items():
            entry = {k: v for k, v in m.items() if k != 'test_size'}
            if name in self.cv_scores:
                entry.update(self.cv_scores[name])
            result[name] = entry
        return result


def _aqi_level(aqi: int) -> str:
    if aqi <= 50: return '优'
    elif aqi <= 100: return '良'
    elif aqi <= 150: return '轻度污染'
    elif aqi <= 200: return '中度污染'
    elif aqi <= 300: return '重度污染'
    return '严重污染'

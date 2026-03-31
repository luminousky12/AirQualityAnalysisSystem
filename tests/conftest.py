"""
测试配置与公共 fixtures
"""

import os
import pytest
from datetime import date

from app import create_app
from app.extensions import db as _db
from app.models.user import User
from app.models.air_quality import AirQuality
from app.models.weather import Weather


@pytest.fixture(scope='session')
def app():
    """创建测试用 Flask 应用"""
    app = create_app('testing')
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture(scope='function')
def db(app):
    """每个测试函数独立的数据库会话"""
    with app.app_context():
        yield _db
        _db.session.rollback()
        # 清理所有表数据
        for table in reversed(_db.metadata.sorted_tables):
            _db.session.execute(table.delete())
        _db.session.commit()


@pytest.fixture
def client(app):
    """测试客户端"""
    return app.test_client()


@pytest.fixture
def sample_user(db):
    """创建测试用户"""
    user = User(
        username='testuser',
        email='test@example.com',
        role='user',
    )
    user.set_password('test123456')
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def admin_user(db):
    """创建管理员用户"""
    user = User(
        username='admin',
        email='admin@example.com',
        role='admin',
    )
    user.set_password('admin123456')
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def sample_air_quality_data(db):
    """创建测试用空气质量数据（北京 30 天，每天 24 小时）"""
    records = []
    base_date = date(2024, 7, 1)
    for day in range(30):
        current = date(2024, 7, 1 + day) if 1 + day <= 31 else date(2024, 8, 1 + day - 31)
        for hour in range(24):
            import random
            random.seed(day * 24 + hour)
            aqi = random.randint(30, 200)
            records.append(AirQuality(
                city='北京',
                date=current,
                hour=hour,
                aqi=aqi,
                pm25=random.randint(10, 150),
                pm10=random.randint(20, 200),
                so2=random.randint(5, 50),
                no2=random.randint(10, 80),
                co=random.uniform(0.5, 5.0),
                o3=random.randint(20, 150),
                quality_level=_get_level(aqi),
            ))
    db.session.add_all(records)
    db.session.commit()
    return records


@pytest.fixture
def sample_multi_city_data(db):
    """创建测试用多城市空气质量数据"""
    records = []
    cities = ['北京', '上海', '广州']
    import random

    for city in cities:
        for day in range(20):
            current = date(2024, 7, 1 + day) if 1 + day <= 31 else date(2024, 8, 1 + day - 31)
            for hour in [0, 12]:
                random.seed(day * 100 + hour + hash(city))
                aqi = random.randint(30, 180)
                records.append(AirQuality(
                    city=city,
                    date=current,
                    hour=hour,
                    aqi=aqi,
                    pm25=random.randint(10, 120),
                    pm10=random.randint(20, 160),
                    so2=random.randint(5, 40),
                    no2=random.randint(10, 60),
                    co=random.uniform(0.5, 4.0),
                    o3=random.randint(20, 120),
                    quality_level=_get_level(aqi),
                ))
    db.session.add_all(records)
    db.session.commit()
    return records


@pytest.fixture
def sample_weather_data(db):
    """创建测试用气象数据"""
    records = []
    import random

    for day in range(30):
        current = date(2024, 7, 1 + day) if 1 + day <= 31 else date(2024, 8, 1 + day - 31)
        random.seed(day)
        records.append(Weather(
            city='北京',
            date=current,
            temperature=random.uniform(20, 35),
            humidity=random.uniform(40, 90),
            wind_speed=random.uniform(0.5, 8.0),
            precipitation=random.choice([0, 0, 0, 0, random.uniform(0.1, 10)]),
        ))
    db.session.add_all(records)
    db.session.commit()
    return records


def _get_level(aqi):
    if aqi <= 50: return '优'
    elif aqi <= 100: return '良'
    elif aqi <= 150: return '轻度污染'
    elif aqi <= 200: return '中度污染'
    elif aqi <= 300: return '重度污染'
    return '严重污染'

from datetime import datetime
from app.extensions import db


class AirQuality(db.Model):
    """空气质量数据模型"""
    __tablename__ = 'air_quality'
    __table_args__ = (
        db.UniqueConstraint('city', 'date', 'hour', name='uq_city_date_hour'),
        db.Index('idx_city', 'city'),
        db.Index('idx_date', 'date'),
        db.Index('idx_city_date', 'city', 'date'),
        db.Index('idx_city_hour', 'city', 'hour'),
        db.Index('idx_quality_level', 'quality_level'),
        db.Index('idx_city_date_hour', 'city', 'date', 'hour'),
    )

    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(50), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    hour = db.Column(db.Integer, default=0)  # 小时 0-23

    # 空气质量指标
    aqi = db.Column(db.Integer)
    pm25 = db.Column(db.Float)  # μg/m³
    pm10 = db.Column(db.Float)  # μg/m³
    so2 = db.Column(db.Float)   # μg/m³
    no2 = db.Column(db.Float)   # μg/m³
    co = db.Column(db.Float)    # mg/m³
    o3 = db.Column(db.Float)    # μg/m³

    # 污染等级
    quality_level = db.Column(db.String(20))  # 优/良/轻度污染/中度污染/重度污染/严重污染

    # 主要污染物
    primary_pollutant = db.Column(db.String(20))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'city': self.city,
            'date': self.date.strftime('%Y-%m-%d') if self.date else None,
            'hour': self.hour,
            'aqi': self.aqi,
            'pm25': self.pm25,
            'pm10': self.pm10,
            'so2': self.so2,
            'no2': self.no2,
            'co': self.co,
            'o3': self.o3,
            'quality_level': self.quality_level,
            'primary_pollutant': self.primary_pollutant,
        }

    def __repr__(self):
        return f'<AirQuality {self.city} {self.date} AQI={self.aqi}>'

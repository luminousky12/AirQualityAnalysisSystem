from datetime import datetime
from app.extensions import db


class Weather(db.Model):
    """气象数据模型"""
    __tablename__ = 'weather'
    __table_args__ = (
        db.UniqueConstraint('city', 'date', name='uq_weather_city_date'),
        db.Index('idx_weather_city', 'city'),
        db.Index('idx_weather_date', 'date'),
        db.Index('idx_weather_city_date', 'city', 'date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(50), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)

    # 气象指标
    temperature = db.Column(db.Float)    # 摄氏度
    humidity = db.Column(db.Float)       # 百分比
    wind_speed = db.Column(db.Float)     # m/s
    wind_direction = db.Column(db.String(20))  # 风向
    weather_type = db.Column(db.String(30))    # 天气类型（晴/多云/雨等）
    precipitation = db.Column(db.Float)        # 降水量 mm
    pressure = db.Column(db.Float)              # 气压 hPa

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'city': self.city,
            'date': self.date.strftime('%Y-%m-%d') if self.date else None,
            'temperature': self.temperature,
            'humidity': self.humidity,
            'wind_speed': self.wind_speed,
            'wind_direction': self.wind_direction,
            'weather_type': self.weather_type,
            'precipitation': self.precipitation,
            'pressure': self.pressure,
        }

    def __repr__(self):
        return f'<Weather {self.city} {self.date}>'

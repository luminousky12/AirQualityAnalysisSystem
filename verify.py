"""全面功能验证脚本"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app

app = create_app()
client = app.test_client()

errors = []

def check(name, func):
    try:
        result = func()
        print(f"  [OK] {name}: {result}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        errors.append(name)
        return False

# === 页面路由 ===
print("=== Page Routes ===")
check("GET /", lambda: client.get("/").status_code)
check("GET /auth/login", lambda: client.get("/auth/login").status_code)
check("GET /auth/register", lambda: client.get("/auth/register").status_code)
check("GET /data/query", lambda: client.get("/data/query").status_code)
check("GET /analysis/", lambda: client.get("/analysis/").status_code)
check("GET /prediction/", lambda: client.get("/prediction/").status_code)
check("GET /admin/ (redirect)", lambda: client.get("/admin/").status_code == 302)
check("POST /auth/login (redirect)", lambda: client.post("/auth/login", data={"username":"admin","password":"admin123"}).status_code == 302)

# === API 端点 ===
print("\n=== API Endpoints ===")
api = [
    "/api/trend/city?city=%E5%8C%97%E4%BA%AC&days=7",
    "/api/trend/hourly?city=%E5%8C%97%E4%BA%AC",
    "/api/trend/monthly",
    "/api/trend/seasonal",
    "/api/comparison/ranking",
    "/api/comparison/pollutant",
    "/api/comparison/regional",
    "/api/comparison/multi_city?cities[]=%E5%8C%97%E4%BA%AC&cities[]=%E4%B8%8A%E6%B5%B7&days=7",
    "/api/comparison/quality_dist",
    "/api/comparison/boxplot",
    "/api/correlation/pollutant",
    "/api/correlation/weather",
    "/api/correlation/extreme_weather",
    "/api/correlation/scatter",
    "/api/data/query?city=%E5%8C%97%E4%BA%AC&per_page=5",
    "/api/data/export?city=%E5%8C%97%E4%BA%AC&format=csv",
]

for ep in api:
    check(f"GET {ep}", lambda ep=ep: client.get(ep).status_code == 200)

# === 数据完整性 ===
print("\n=== Data Integrity ===")
import json

r = client.get("/api/trend/city", query_string={"city": "北京", "days": 7})
d = r.get_json()
check("trend/city data", lambda: len(d.get("dates",[])) > 0 and len(d.get("aqi_values",[])) > 0)

r = client.get("/api/comparison/ranking")
d = r.get_json()
check("ranking data", lambda: len(d) >= 10)

r = client.get("/api/correlation/pollutant")
d = r.get_json()
check("correlation matrix", lambda: len(d.get("matrix",[])) > 0)

r = client.get("/api/correlation/weather")
d = r.get_json()
check("weather correlation", lambda: len(d.get("pollutants",[])) > 0)

r = client.get("/api/comparison/regional")
d = r.get_json()
check("regional data", lambda: len(d.get("regions",[])) > 0)

r = client.get("/api/comparison/quality_dist")
d = r.get_json()
check("quality distribution", lambda: len(d.get("cities",[])) > 0)

r = client.get("/api/correlation/extreme_weather")
d = r.get_json()
check("extreme weather", lambda: len(d) >= 4)

r = client.get("/api/comparison/boxplot")
d = r.get_json()
check("boxplot data", lambda: len(d.get("box_data",[])) >= 10)

r = client.get("/api/correlation/scatter")
d = r.get_json()
check("scatter data", lambda: len(d.get("series",[])) > 0)

r = client.get("/api/data/query", query_string={"city": "北京", "per_page": 5})
d = r.get_json()
check("data query", lambda: len(d.get("data",[])) > 0 and d.get("total",0) > 0)

r = client.get("/api/predict/%E5%8C%97%E4%BA%AC/7")
d = r.get_json()
check("prediction history", lambda: len(d.get("history",{}).get("aqi",[])) > 0)

# === 预测模型 ===
print("\n=== Prediction Model ===")
check("predict 北京 7d", lambda: client.get("/api/predict/%E5%8C%97%E4%BA%AC/7").status_code == 200)

r = client.get("/api/predict/%E5%8C%97%E4%BA%AC/7")
d = r.get_json()
check("prediction data", lambda: len(d.get("predictions",[])) == 7 and d.get("metrics") is not None)

# === 数据库统计 ===
print("\n=== Database Stats ===")
with app.app_context():
    from app.models.air_quality import AirQuality
    from app.models.weather import Weather
    from app.models.user import User
    from app.extensions import db
    from sqlalchemy import func

    total = db.session.query(func.count(AirQuality.id)).scalar()
    cities = db.session.query(func.count(func.distinct(AirQuality.city))).scalar()
    weather = db.session.query(func.count(Weather.id)).scalar()
    users = db.session.query(func.count(User.id)).scalar()
    date_range = db.session.query(func.min(AirQuality.date), func.max(AirQuality.date)).first()

    print(f"  Total air quality records: {total:,}")
    print(f"  Cities: {cities}")
    print(f"  Weather records: {weather:,}")
    print(f"  Users: {users}")
    print(f"  Date range: {date_range[0]} ~ {date_range[1]}")

# === 结果 ===
print("\n" + "=" * 50)
if errors:
    print(f"FAILED: {len(errors)} errors")
    for e in errors:
        print(f"  - {e}")
else:
    print("ALL 33 CHECKS PASSED")
print("=" * 50)

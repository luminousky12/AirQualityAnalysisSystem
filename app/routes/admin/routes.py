from flask import render_template, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from app.routes.admin import bp
from app.extensions import db
from app.models.air_quality import AirQuality
from app.models.weather import Weather
from app.models.user import User


@bp.before_request
@login_required
def require_admin():
    if not current_user.is_admin():
        flash('您没有权限访问管理后台。', 'danger')
        return redirect(url_for('dashboard.index'))


@bp.route('/')
def index():
    """管理后台首页"""
    user_count = User.query.count()
    total_records = AirQuality.query.count()
    city_count = db.session.query(func.count(func.distinct(AirQuality.city))).scalar() or 0
    date_end = db.session.query(func.max(AirQuality.date)).scalar()
    weather_count = Weather.query.count()

    return render_template('admin/index.html',
        user_count=user_count,
        total_records=total_records,
        city_count=city_count,
        date_end=str(date_end)[-5:] if date_end else '--',
        weather_count=weather_count,
    )


@bp.route('/users')
def users():
    """用户管理"""
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users)


@bp.route('/crawler')
def crawler():
    """数据采集管理"""
    from app.crawler.data_manager import DataManager
    manager = DataManager()
    stats = manager.get_data_stats()
    return render_template('admin/crawler.html', stats=stats)


@bp.route('/preprocess')
def preprocess():
    """数据预处理"""
    return render_template('admin/preprocess.html')


@bp.route('/api/preprocess', methods=['POST'])
def api_preprocess():
    """执行数据预处理 API"""
    from app.preprocessing.pipeline import PreprocessingPipeline

    pipeline = PreprocessingPipeline()
    report = pipeline.run(dry_run=False)
    return jsonify({'success': True, 'report': report})


@bp.route('/api/quality_report')
def api_quality_report():
    """获取数据质量报告 API"""
    from app.preprocessing.quality_report import DataQualityAssessor

    assessor = DataQualityAssessor()
    report = assessor.generate_report()
    return jsonify(report)

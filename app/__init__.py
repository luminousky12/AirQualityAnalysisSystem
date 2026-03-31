import os
from flask import Flask
from dotenv import load_dotenv

from app.config import config
from app.extensions import db, login_manager, migrate


def create_app(config_name=None):
    """Flask 应用工厂"""
    load_dotenv()

    app = Flask(__name__)

    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    app.config.from_object(config[config_name])

    # 初始化扩展
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    # Flask-Login 用户加载回调
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # 注册蓝图
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.routes.dashboard import bp as dashboard_bp
    app.register_blueprint(dashboard_bp)

    from app.routes.data_manage import bp as data_manage_bp
    app.register_blueprint(data_manage_bp, url_prefix='/data')

    from app.routes.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    from app.routes.api import bp as api_bp
    app.register_blueprint(api_bp)

    from app.routes.prediction import bp as prediction_bp
    app.register_blueprint(prediction_bp, url_prefix='/prediction')

    from app.routes.analysis import bp as analysis_bp
    app.register_blueprint(analysis_bp, url_prefix='/analysis')

    # 注册上下文处理器
    @app.context_processor
    def inject_globals():
        return {'app_name': '城市空气质量数据分析系统'}

    # 错误处理
    register_error_handlers(app)

    return app


def register_error_handlers(app):
    """注册错误处理器"""

    @app.errorhandler(404)
    def page_not_found(e):
        return '页面未找到', 404

    @app.errorhandler(500)
    def internal_error(e):
        db.session.rollback()
        return '服务器内部错误', 500

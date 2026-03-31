from flask import Blueprint, render_template

bp = Blueprint('analysis', __name__)


@bp.route('/')
def index():
    """数据分析页面"""
    return render_template('analysis/index.html')

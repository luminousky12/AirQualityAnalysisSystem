from flask import render_template
from app.routes.prediction import bp


@bp.route('/')
def index():
    """预测页面"""
    return render_template('prediction/index.html')

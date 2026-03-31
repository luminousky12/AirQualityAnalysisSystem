from flask import render_template
from app.routes.data_manage import bp


@bp.route('/query')
def query():
    """数据查询"""
    return render_template('analysis/data_query.html')

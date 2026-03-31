from flask import Blueprint

bp = Blueprint('data_manage', __name__)

from app.routes.data_manage import routes  # noqa: E402, F401

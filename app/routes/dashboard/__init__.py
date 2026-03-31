from flask import Blueprint

bp = Blueprint('dashboard', __name__)

from app.routes.dashboard import routes  # noqa: E402, F401

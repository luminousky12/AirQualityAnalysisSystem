from flask import Blueprint

bp = Blueprint('prediction', __name__)

from app.routes.prediction import routes

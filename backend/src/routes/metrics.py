import logging

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from services.metrics_service import get_metrics_summary

logger = logging.getLogger(__name__)

metrics_bp = Blueprint("metrics", __name__)


@metrics_bp.route("/summary", methods=["GET"])
@jwt_required()
def metrics_summary():
    summary = get_metrics_summary()
    return jsonify(summary), 200

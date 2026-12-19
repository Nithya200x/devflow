import logging

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from services.metrics_service import get_metrics_summary
from services.remote_write_service import get_remote_write_service

logger = logging.getLogger(__name__)

metrics_bp = Blueprint("metrics", __name__)


@metrics_bp.route("/summary", methods=["GET"])
@jwt_required()
def metrics_summary():
    summary = get_metrics_summary()
    return jsonify(summary), 200


@metrics_bp.route("/remote-write/status", methods=["GET"])
@jwt_required()
def remote_write_status():
    service = get_remote_write_service()
    return jsonify(service.get_status()), 200

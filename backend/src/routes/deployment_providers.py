import os
import logging
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.deployment_provider_sync import get_deployment_provider_sync_service

logger = logging.getLogger(__name__)

deployment_providers_bp = Blueprint("deployment_providers", __name__)


@deployment_providers_bp.route("/sync", methods=["POST"])
@jwt_required()
def sync_deployments():
    """Trigger sync of deployments from Render and/or Vercel."""
    username = get_jwt_identity()
    data = request.get_json() or {}
    
    provider = data.get("provider", "all")  # all, render, vercel
    limit = data.get("limit", 20)
    
    service = get_deployment_provider_sync_service()
    result = service.sync_user_deployments(username, provider, limit)
    
    return jsonify(result), 200


@deployment_providers_bp.route("/deployments", methods=["GET"])
@jwt_required()
def get_deployments():
    """Get all deployments (GitHub Actions, Render, Vercel, etc.) for the user."""
    username = get_jwt_identity()
    
    # Parse filters
    filters = {}
    if request.args.get("provider"):
        filters["provider"] = request.args.get("provider")
    if request.args.get("status"):
        filters["status"] = request.args.get("status")
    if request.args.get("branch"):
        filters["branch"] = request.args.get("branch")
    if request.args.get("repo"):
        filters["repo"] = request.args.get("repo")
    
    limit = request.args.get("limit", 50, type=int)
    offset = request.args.get("offset", 0, type=int)
    
    service = get_deployment_provider_sync_service()
    result = service.get_all_deployments(username, filters, limit, offset)
    
    return jsonify(result), 200


@deployment_providers_bp.route("/status", methods=["GET"])
@jwt_required()
def get_provider_status():
    """Get configuration status for deployment providers."""
    # Check Render config
    render_configured = bool(os.getenv("RENDER_API_KEY") and os.getenv("RENDER_SERVICE_ID"))
    
    # Check Vercel config
    vercel_configured = bool(os.getenv("VERCEL_API_TOKEN") and os.getenv("VERCEL_PROJECT_ID"))
    
    return jsonify({
        "render": {
            "configured": render_configured,
            "service_id": os.getenv("RENDER_SERVICE_ID", "") if render_configured else None,
        },
        "vercel": {
            "configured": vercel_configured,
            "project_id": os.getenv("VERCEL_PROJECT_ID", "") if vercel_configured else None,
            "team_id": os.getenv("VERCEL_TEAM_ID", "") if vercel_configured else None,
        },
        "github_actions": True,  # Always available via PAT
    }), 200
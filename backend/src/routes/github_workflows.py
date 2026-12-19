import logging
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.github_workflow_sync import get_github_workflow_sync_service
from models import User, ConnectedProject, GitHubWorkflowRun

logger = logging.getLogger(__name__)

github_workflows_bp = Blueprint("github_workflows", __name__)


@github_workflows_bp.route("/sync", methods=["POST"])
@jwt_required()
def sync_workflows():
    """Trigger sync of GitHub Actions workflow runs for connected repositories."""
    username = get_jwt_identity()
    data = request.get_json() or {}
    
    per_repo = data.get("per_repo", 30)
    since_days = data.get("since_days", 7)
    
    service = get_github_workflow_sync_service()
    result = service.sync_user_workflows(username, per_repo, since_days)
    
    return jsonify(result), 200


@github_workflows_bp.route("/runs", methods=["GET"])
@jwt_required()
def get_workflow_runs():
    """Get workflow runs for the authenticated user's connected repositories."""
    username = get_jwt_identity()
    
    # Parse filters
    filters = {}
    if request.args.get("repo"):
        filters["repo"] = request.args.get("repo")
    if request.args.get("status"):
        filters["status"] = request.args.get("status")
    if request.args.get("conclusion"):
        filters["conclusion"] = request.args.get("conclusion")
    if request.args.get("branch"):
        filters["branch"] = request.args.get("branch")
    if request.args.get("provider"):
        filters["provider"] = request.args.get("provider")
    if request.args.get("since"):
        filters["since"] = request.args.get("since")
    
    limit = request.args.get("limit", 50, type=int)
    offset = request.args.get("offset", 0, type=int)
    
    service = get_github_workflow_sync_service()
    result = service.get_workflow_runs(username, filters, limit, offset)
    
    return jsonify(result), 200


@github_workflows_bp.route("/repos", methods=["GET"])
@jwt_required()
def get_repos_with_workflows():
    """Get list of repositories that have workflow runs for the user."""
    username = get_jwt_identity()
    
    service = get_github_workflow_sync_service()
    repos = service.get_repos_for_user(username)
    
    return jsonify({"repos": repos}), 200


@github_workflows_bp.route("/runs/<int:run_id>/jobs", methods=["GET"])
@jwt_required()
def get_workflow_run_jobs(run_id):
    """Get jobs for a specific workflow run."""
    username = get_jwt_identity()
    user = User.query.filter_by(username=username).first()
    
    if not user or not user.github_token:
        return jsonify({"msg": "GitHub not connected"}), 401
    
    # Get the workflow run from DB to verify ownership
    run = GitHubWorkflowRun.query.get(run_id)
    if not run:
        return jsonify({"msg": "Workflow run not found"}), 404
    
    # Verify user has access to this repo
    project = ConnectedProject.query.filter_by(
        connected_by=username,
        github_owner=run.repo_owner,
        github_repo=run.repo_name,
        status="active"
    ).first()
    
    if not project:
        return jsonify({"msg": "Repository not connected"}), 403
    
    from services.github_service import GitHubService
    from services.github_auth import PATGitHubAuth
    
    auth = PATGitHubAuth(user.github_token)
    gh = GitHubService(auth)
    
    try:
        jobs = gh.get_workflow_run_jobs(run.repo_owner, run.repo_name, run.run_id)
        return jsonify({"jobs": jobs}), 200
    except Exception as e:
        logger.error(f"Failed to fetch workflow run jobs: {e}")
        return jsonify({"msg": str(e)}), 502
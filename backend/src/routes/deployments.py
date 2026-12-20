import json
import time
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from schemas.validators import DeploymentCreateSchema, load_or_errors
from services.deployment_service import DeploymentService, DeploymentServiceError
from models import ConnectedProject
from utils.rbac import admin_required
from utils.metrics import record_deployment

deployments_bp = Blueprint('deployments', __name__)


@deployments_bp.route('', methods=['GET'])
@jwt_required()
def list_deployments():
    project_id = request.args.get('project_id', type=int)
    try:
        # Reconcile stale deployments before returning
        current_username = get_jwt_identity()
        from models import User
        user = User.query.filter_by(username=current_username).first()
        DeploymentService.reconcile_stale_deployments(user)
        
        deployments = DeploymentService.get_all(project_id=project_id)
        return jsonify(deployments), 200
    except DeploymentServiceError as e:
        return jsonify({"msg": str(e)}), 400


@deployments_bp.route('', methods=['POST'])
@jwt_required()
def create_deployment():
    current_username = get_jwt_identity()
    data = request.get_json() or {}
    cleaned, errors = load_or_errors(DeploymentCreateSchema(), data)
    if errors:
        return jsonify({"msg": "Validation failed", "errors": errors}), 400

    project_id = cleaned['project_id']
    branch = cleaned['branch']
    commit_sha = cleaned['commit_sha']
    environment = cleaned['environment']
    demo_mode = data.get('demo_mode', False)
    force_failure = data.get('force_failure', False)

    project = ConnectedProject.query.filter_by(id=project_id, connected_by=current_username).first()
    if not project:
        return jsonify({"msg": "Project not found"}), 404

    start = time.monotonic()
    try:
        dep = DeploymentService.trigger_deployment(
            project_id=project.id,
            branch=branch,
            commit_sha=commit_sha,
            environment=environment,
            triggered_by=current_username,
            demo_mode=demo_mode,
            force_failure=force_failure,
        )
        duration = time.monotonic() - start
        status = dep.get("status", "success") if isinstance(dep, dict) else "success"
        record_deployment(environment, status, duration)
        from services.repository_health_service import get_health_service
        get_health_service().invalidate(project_id)
        return jsonify(dep), 201
    except DeploymentServiceError as e:
        duration = time.monotonic() - start
        record_deployment(environment, "failed", duration)
        return jsonify({"msg": str(e)}), 502


@deployments_bp.route('/latest', methods=['GET'])
@jwt_required()
def get_latest_deployment():
    current_username = get_jwt_identity()
    project_id = request.args.get('project_id', type=int)
    if not project_id:
        return jsonify({"msg": "project_id required"}), 400
    
    project = ConnectedProject.query.filter_by(id=project_id, connected_by=current_username).first()
    if not project:
        return jsonify({"msg": "Project not found"}), 404
    
    try:
        dep = DeploymentService.get_latest_deployment(project_id)
        if not dep:
            return jsonify(None), 200
        return jsonify(dep), 200
    except DeploymentServiceError as e:
        return jsonify({"msg": str(e)}), 400


@deployments_bp.route('/<int:deployment_id>', methods=['GET'])
@jwt_required()
def get_deployment(deployment_id):
    current_username = get_jwt_identity()
    try:
        dep = DeploymentService.get_by_id(deployment_id)
        project = ConnectedProject.query.filter_by(id=dep["project_id"], connected_by=current_username).first()
        if not project:
            return jsonify({"msg": "Deployment not found for this user"}), 404
        return jsonify(dep), 200
    except DeploymentServiceError as e:
        return jsonify({"msg": str(e)}), 404


@deployments_bp.route('/<int:deployment_id>/rollback', methods=['POST'])
@jwt_required()
@admin_required
def rollback_deployment(deployment_id):
    current_username = get_jwt_identity()
    try:
        dep = DeploymentService.get_by_id(deployment_id)
        project = ConnectedProject.query.filter_by(id=dep["project_id"], connected_by=current_username).first()
        if not project:
            return jsonify({"msg": "Deployment not found for this user"}), 404

        result = DeploymentService.rollback_deployment(deployment_id, current_username)
        from services.repository_health_service import get_health_service
        get_health_service().invalidate(dep["project_id"])
        return jsonify(result), 201
    except DeploymentServiceError as e:
        return jsonify({"msg": str(e)}), 502


@deployments_bp.route('/<int:deployment_id>/logs', methods=['GET'])
@jwt_required()
def get_deployment_logs(deployment_id):
    current_username = get_jwt_identity()
    try:
        dep = DeploymentService.get_by_id(deployment_id)
        project = ConnectedProject.query.filter_by(id=dep["project_id"], connected_by=current_username).first()
        if not project:
            return jsonify({"msg": "Deployment not found for this user"}), 404

        logs = json.loads(dep.get("logs_json", "{}")) if isinstance(dep.get("logs_json"), str) else dep.get("logs_json", {})
        log_entries = []
        for key, value in logs.items():
            log_entries.append({
                "stage": key,
                "message": value if isinstance(value, str) else json.dumps(value, default=str),
                "timestamp": dep.get("started_at", ""),
            })
        return jsonify({"logs": log_entries, "deployment_id": deployment_id}), 200
    except DeploymentServiceError as e:
        return jsonify({"msg": str(e)}), 404


@deployments_bp.route('/<int:deployment_id>/rollout-status', methods=['GET'])
@jwt_required()
def deployment_rollout_status(deployment_id):
    current_username = get_jwt_identity()
    try:
        dep = DeploymentService.get_by_id(deployment_id)
        project = ConnectedProject.query.filter_by(id=dep["project_id"], connected_by=current_username).first()
        if not project:
            return jsonify({"msg": "Deployment not found for this user"}), 404

        status = DeploymentService.get_rollout_status(deployment_id)
        return jsonify(status), 200
    except DeploymentServiceError as e:
        return jsonify({"msg": str(e)}), 400

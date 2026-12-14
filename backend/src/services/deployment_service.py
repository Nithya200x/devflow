import json
import logging
import os
import time
from datetime import datetime, timedelta

from extensions import db
from models import Deployment, ConnectedProject, User
from utils.time import now, to_iso
from utils.encryption import decrypt_token
from services.github_auth import PATGitHubAuth
from services.github_actions_service import GitHubActionsService, _format_run
from services.kubernetes_service import KubernetesService
from orchestration.events.event_types import DeploymentFailed
from orchestration.services.orchestration_service import get_orchestrator

logger = logging.getLogger(__name__)

DEPLOY_TIMEOUT_MINUTES = int(os.getenv("DEPLOY_TIMEOUT_MINUTES", "15"))


class DeploymentServiceError(Exception):
    pass


DEPLOYMENT_STATUSES = [
    "queued", "building", "deploying", "success", "failed", "rolled_back",
]


class DeploymentService:

    @staticmethod
    def _get_gh_actions(user: User) -> GitHubActionsService:
        if not user or not user.github_token:
            raise DeploymentServiceError("GitHub not connected")
        token = decrypt_token(user.github_token)
        auth = PATGitHubAuth(token)
        return GitHubActionsService(auth)

    @staticmethod
    def _get_k8s() -> KubernetesService:
        ks = KubernetesService()
        ks.connect()
        return ks

    @staticmethod
    def trigger_deployment(
        project_id: int,
        branch: str,
        commit_sha: str,
        environment: str,
        triggered_by: str,
        demo_mode: bool = False,
        force_failure: bool = False,
    ) -> dict:
        project = ConnectedProject.query.filter_by(id=project_id).first()
        if not project:
            raise DeploymentServiceError("Project not found")
        if not project.github_owner or not project.github_repo:
            raise DeploymentServiceError("Project has no GitHub repository configured")

        user = User.query.filter_by(username=triggered_by).first()
        
        # Demo mode: simulate deployment without GitHub
        if demo_mode or not user or not user.github_token:
            return DeploymentService._trigger_demo_deployment(
                project_id, branch, commit_sha, environment, triggered_by, force_failure
            )

        gh = DeploymentService._get_gh_actions(user)

        if not commit_sha:
            commit_sha = gh.get_commit_sha(project.github_owner, project.github_repo, branch)

        dep = Deployment(
            project_id=project.id,
            repository=project.full_name,
            commit_sha=commit_sha,
            branch=branch,
            environment=environment,
            status="queued",
            triggered_by=triggered_by,
            started_at=now(),
        )
        db.session.add(dep)
        db.session.commit()

        try:
            from utils.time import to_iso
            dispatch_time = to_iso(now())
            
            gh.trigger_workflow_dispatch(
                owner=project.github_owner,
                repo=project.github_repo,
                workflow_id="deploy.yml",
                ref=branch,
                inputs={
                    "environment": environment,
                    "commit_sha": commit_sha,
                },
            )
            
            # Find the workflow run by matching dispatch time and ref
            try:
                run = gh.find_workflow_run_by_dispatch(
                    owner=project.github_owner,
                    repo=project.github_repo,
                    workflow_id="deploy.yml",
                    ref=branch,
                    sha=commit_sha,
                    since=dispatch_time,
                    max_retries=10,
                    retry_interval=1,
                )
                if run and run.get("id"):
                    dep.workflow_run_id = run["id"]
                    logger.info("Deployment %s linked to workflow run %s", dep.deployment_id, run["id"])
            except Exception as e:
                logger.warning("Failed to fetch workflow run ID for deployment %s: %s", dep.deployment_id, e)
            
            dep.status = "building"
            db.session.commit()
            logger.info(
                "Deployment %s triggered: %s/%s ref=%s env=%s",
                dep.deployment_id, project.github_owner, project.github_repo, branch, environment,
            )
        except Exception as e:
            dep.status = "failed"
            dep.logs_json = json.dumps({"error": str(e)})
            db.session.commit()
            # Emit DEPLOYMENT_FAILED orchestration event
            DeploymentService._emit_deployment_failed(dep, str(e))
            logger.error("Failed to trigger workflow dispatch: %s", e)
            raise DeploymentServiceError(f"Failed to trigger deployment: {e}")

        return DeploymentService._deployment_to_dict(dep)

    @staticmethod
    def _trigger_demo_deployment(
        project_id: int,
        branch: str,
        commit_sha: str,
        environment: str,
        triggered_by: str,
        force_failure: bool = False,
    ) -> dict:
        """Simulate a deployment with staged steps and real timestamps."""
        project = ConnectedProject.query.filter_by(id=project_id).first()
        if not project:
            raise DeploymentServiceError("Project not found")

        # Generate a fake commit SHA if not provided
        if not commit_sha:
            import uuid
            commit_sha = uuid.uuid4().hex[:12]

        dep = Deployment(
            project_id=project.id,
            repository=project.full_name,
            commit_sha=commit_sha,
            branch=branch,
            environment=environment,
            status="building",
            triggered_by=triggered_by,
            started_at=now(),
            logs_json=json.dumps({"mode": "demo", "steps": []}),
        )
        db.session.add(dep)
        db.session.commit()

        # Simulate staged steps with real timestamps
        steps = [
            ("checkout", "Checking out code", 2),
            ("build", "Building application", 4),
            ("test", "Running tests", 3),
            ("deploy", f"Deploying to {environment}", 3),
        ]

        logs = {"mode": "demo", "steps": []}
        start_time = now()
        
        for step_key, step_name, duration in steps:
            step_start = now()
            logs["steps"].append({
                "stage": step_key,
                "name": step_name,
                "status": "running",
                "started_at": to_iso(step_start),
                "completed_at": None,
                "conclusion": None,
            })
            dep.logs_json = json.dumps(logs)
            db.session.commit()
            
            # Simulate time passing (in real demo, this would be async)
            time.sleep(0.1)  # Brief pause for demo effect
            
            step_end = now()
            step_conclusion = "failure" if (force_failure and step_key == "deploy") else "success"
            for s in logs["steps"]:
                if s["stage"] == step_key:
                    s["status"] = "completed"
                    s["completed_at"] = to_iso(step_end)
                    s["conclusion"] = step_conclusion
                    break
            dep.logs_json = json.dumps(logs)
            db.session.commit()
            
            if step_conclusion == "failure":
                break

        # Finalize deployment status
        if force_failure:
            dep.status = "failed"
            logs["error"] = "Demo deployment failed intentionally at deploy stage"
            # Emit DEPLOYMENT_FAILED orchestration event
            DeploymentService._emit_deployment_failed(dep, logs["error"])
        else:
            dep.status = "success"
            dep.rollback_available = True
        
        dep.completed_at = now()
        dep.logs_json = json.dumps(logs)
        db.session.commit()
        
        logger.info("Demo deployment %s completed with status: %s", dep.deployment_id, dep.status)
        return DeploymentService._deployment_to_dict(dep)

    @staticmethod
    def get_all(project_id: int = None) -> list:
        query = Deployment.query
        if project_id is not None:
            query = query.filter_by(project_id=project_id)
        deployments = query.order_by(Deployment.created_at.desc()).all()
        return [DeploymentService._deployment_to_dict(d) for d in deployments]

    @staticmethod
    def get_by_id(deployment_id: int) -> dict:
        dep = Deployment.query.get_or_404(deployment_id)
        return DeploymentService._deployment_to_dict(dep)

    @staticmethod
    def get_latest_deployment(project_id: int) -> dict:
        dep = Deployment.query.filter_by(project_id=project_id).order_by(Deployment.created_at.desc()).first()
        if not dep:
            return None
        return DeploymentService._deployment_to_dict(dep)

    @staticmethod
    def get_by_deployment_id(deployment_id: str) -> dict:
        dep = Deployment.query.filter_by(deployment_id=deployment_id).first()
        if not dep:
            raise DeploymentServiceError("Deployment not found")
        return DeploymentService._deployment_to_dict(dep)

    @staticmethod
    def rollback_deployment(deployment_id: int, triggered_by: str) -> dict:
        dep = Deployment.query.get_or_404(deployment_id)
        project = ConnectedProject.query.filter_by(id=dep.project_id).first()
        if not project:
            raise DeploymentServiceError("Project not found")

        k8s = DeploymentService._get_k8s()
        ns = project.kubernetes_namespace
        dep_name = project.kubernetes_deployment

        if not ns or not dep_name:
            raise DeploymentServiceError("Project has no Kubernetes deployment configured")

        current = k8s.get_deployment(dep_name, ns)
        if not current:
            raise DeploymentServiceError(f"Deployment {ns}/{dep_name} not found in cluster")

        current_image = current["containers"][0]["image"] if current.get("containers") else ""

        rollback_dep = Deployment(
            project_id=dep.project_id,
            repository=dep.repository,
            commit_sha=dep.commit_sha,
            branch=dep.branch,
            environment=dep.environment,
            status="deploying",
            triggered_by=triggered_by,
            started_at=now(),
        )
        db.session.add(rollback_dep)
        db.session.commit()

        try:
            patch_body = {
                "spec": {
                    "template": {
                        "spec": {
                            "containers": [
                                {"name": current["containers"][0]["name"], "image": current_image}
                            ]
                        }
                    }
                }
            }
            result = k8s.patch_deployment(dep_name, ns, patch_body)
            if not result.get("success"):
                raise DeploymentServiceError(f"Kubernetes patch failed: {result.get('error')}")

            rollback_dep.status = "success"
            dep.rollback_available = False
            rollback_dep.logs_json = json.dumps({
                "rollback_from": dep.deployment_id,
                "previous_status": dep.status,
                "image": current_image,
            })
            db.session.commit()
            logger.info(
                "Rollback deployment %s created from deployment %s by %s",
                rollback_dep.deployment_id, dep.deployment_id, triggered_by,
            )
        except Exception as e:
            rollback_dep.status = "failed"
            rollback_dep.logs_json = json.dumps({"error": str(e)})
            db.session.commit()
            raise DeploymentServiceError(f"Rollback failed: {e}")

        return DeploymentService._deployment_to_dict(rollback_dep)

    @staticmethod
    def get_rollout_status(deployment_id: int, project_id: int = None) -> dict:
        dep = Deployment.query.get_or_404(deployment_id)
        if project_id and dep.project_id != project_id:
            raise DeploymentServiceError("Deployment not found for this project")

        project = ConnectedProject.query.filter_by(id=dep.project_id).first()
        if not project:
            raise DeploymentServiceError("Project not found")

        ns = project.kubernetes_namespace
        dep_name = project.kubernetes_deployment
        if not ns or not dep_name:
            return {"status": "not_configured", "message": "No Kubernetes deployment configured for this project"}

        k8s = DeploymentService._get_k8s()
        return k8s.get_rollout_status(dep_name, ns)

    @staticmethod
    def update_status(deployment_id: str, status: str, workflow_run_id: int = None, logs: dict = None) -> dict:
        dep = Deployment.query.filter_by(deployment_id=deployment_id).first()
        if not dep:
            raise DeploymentServiceError("Deployment not found")

        if status not in DEPLOYMENT_STATUSES:
            raise DeploymentServiceError(f"Invalid status: {status}")

        dep.status = status
        if workflow_run_id is not None:
            dep.workflow_run_id = workflow_run_id
        if status in ("success", "failed", "rolled_back"):
            dep.completed_at = now()

        if logs:
            existing = json.loads(dep.logs_json or "{}")
            existing.update(logs)
            dep.logs_json = json.dumps(existing)

        if status == "success":
            dep.rollback_available = True

        db.session.commit()
        logger.info("Deployment %s status updated to %s", deployment_id, status)
        return DeploymentService._deployment_to_dict(dep)

    @staticmethod
    def _deployment_to_dict(d: Deployment) -> dict:
        return {
            "id": d.id,
            "deployment_id": d.deployment_id,
            "project_id": d.project_id,
            "repository": d.repository,
            "commit_sha": d.commit_sha,
            "branch": d.branch,
            "environment": d.environment,
            "status": d.status,
            "workflow_run_id": d.workflow_run_id,
            "started_at": to_iso(d.started_at),
            "completed_at": to_iso(d.completed_at),
            "triggered_by": d.triggered_by,
            "rollback_available": d.rollback_available,
            "logs_json": d.logs_json,
            "deployed_by": d.deployed_by,
            "created_at": to_iso(d.created_at),
        }

    @staticmethod
    def _deployment_to_dict(d: Deployment) -> dict:
        return {
            "id": d.id,
            "deployment_id": d.deployment_id,
            "project_id": d.project_id,
            "repository": d.repository,
            "commit_sha": d.commit_sha,
            "branch": d.branch,
            "environment": d.environment,
            "status": d.status,
            "workflow_run_id": d.workflow_run_id,
            "started_at": to_iso(d.started_at),
            "completed_at": to_iso(d.completed_at),
            "triggered_by": d.triggered_by,
            "rollback_available": d.rollback_available,
            "logs_json": d.logs_json,
            "deployed_by": d.deployed_by,
            "created_at": to_iso(d.created_at),
        }

    @staticmethod
    def _emit_deployment_failed(dep: Deployment, reason: str):
        """Emit a DEPLOYMENT_FAILED orchestration event."""
        try:
            orchestrator = get_orchestrator()
            event = DeploymentFailed(
                deployment_id=dep.deployment_id,
                reason=reason,
                metadata={
                    "repository": dep.repository,
                    "environment": dep.environment,
                    "commit_sha": dep.commit_sha,
                    "branch": dep.branch,
                    "project_id": dep.project_id,
                    "triggered_by": dep.triggered_by,
                }
            )
            orchestrator.process_event(event)
            logger.info("Emitted DEPLOYMENT_FAILED event for deployment %s", dep.deployment_id)
        except Exception as e:
            logger.warning("Failed to emit DEPLOYMENT_FAILED event for %s: %s", dep.deployment_id, e)

    @staticmethod
    def _map_github_conclusion(conclusion: str) -> str:
        """Map GitHub Actions conclusion to deployment status."""
        if conclusion == "success":
            return "success"
        if conclusion in ("failure", "cancelled", "timed_out", "action_required"):
            return "failed"
        if conclusion in ("skipped", "neutral"):
            return "cancelled"
        return "building"

    @staticmethod
    def _fetch_github_run(gh: GitHubActionsService, owner: str, repo: str, run_id: int) -> dict:
        """Fetch a single workflow run by ID."""
        try:
            data = gh._get(f"/repos/{owner}/{repo}/actions/runs/{run_id}")
            # If data is empty or doesn't have an id, treat as not found
            if not data or not data.get("id"):
                return {}
            return _format_run(data)
        except Exception as e:
            logger.warning("Failed to fetch run %s for %s/%s: %s", run_id, owner, repo, e)
            return {}

    @staticmethod
    def _build_logs_from_jobs(jobs: list) -> dict:
        """Build structured logs from GitHub Actions jobs."""
        logs = {}
        for job in jobs:
            job_name = job.get("name", "unknown")
            steps = job.get("steps", [])
            logs[job_name] = {
                "status": job.get("status"),
                "conclusion": job.get("conclusion"),
                "started_at": job.get("started_at"),
                "completed_at": job.get("completed_at"),
                "duration_seconds": job.get("duration_seconds"),
                "steps": [
                    {
                        "name": s.get("name"),
                        "status": s.get("status"),
                        "conclusion": s.get("conclusion"),
                        "started_at": s.get("started_at"),
                        "completed_at": s.get("completed_at"),
                    }
                    for s in steps
                ],
            }
        return logs

    @staticmethod
    def reconcile_stale_deployments(user: User = None) -> dict:
        """
        Reconcile deployments stuck in 'building', 'running', or 'queued' status.
        
        For each deployment with a workflow_run_id, poll GitHub Actions for the run status.
        Map GitHub conclusion to deployment status.
        If deployment is older than DEPLOY_TIMEOUT_MINUTES or has no run_id, mark as failed.
        
        Args:
            user: User to use for GitHub API calls. If None, uses a system user.
            
        Returns:
            Dict with reconciliation results.
        """
        results = {
            "checked": 0,
            "updated": 0,
            "failed_timeout": 0,
            "failed_poll": 0,
            "details": [],
        }
        
        # Find stale deployments
        stale_statuses = ["building", "running", "queued"]
        query = Deployment.query.filter(Deployment.status.in_(stale_statuses))
        
        stale_deployments = query.all()
        if not stale_deployments:
            return results
        
        # Get a user for GitHub API calls
        if user is None:
            user = User.query.filter_by(username="system").first()
            if not user:
                # Create a system user if it doesn't exist
                user = User(
                    username="system",
                    email="system@devflow.local",
                    name="System",
                    role="admin",
                )
                user.set_password("system")
                db.session.add(user)
                db.session.commit()
        
        # Get GitHub token for the user
        if not user or not user.github_token:
            logger.warning("No GitHub token available for reconciliation")
            return results
        
        token = decrypt_token(user.github_token)
        auth = PATGitHubAuth(token)
        gh = GitHubActionsService(auth)
        
        timeout_threshold = now() - timedelta(minutes=DEPLOY_TIMEOUT_MINUTES)
        # Ensure timeout_threshold is timezone-aware for comparison
        from datetime import timezone
        if timeout_threshold.tzinfo is None:
            timeout_threshold = timeout_threshold.replace(tzinfo=timezone.utc)
        
        for dep in stale_deployments:
            results["checked"] += 1
            detail = {"deployment_id": dep.deployment_id, "old_status": dep.status}
            
            try:
                project = ConnectedProject.query.filter_by(id=dep.project_id).first()
                if not project:
                    detail["error"] = "Project not found"
                    results["details"].append(detail)
                    continue
                
                owner = project.github_owner
                repo = project.github_repo
                run_id = dep.workflow_run_id
                
                # Normalize started_at for comparison
                started_at = dep.started_at
                if started_at and started_at.tzinfo is None:
                    started_at = started_at.replace(tzinfo=timezone.utc)
                
                # Check if timed out (no run_id)
                if started_at and started_at < timeout_threshold and not run_id:
                    dep.status = "failed"
                    logs = json.loads(dep.logs_json or "{}")
                    logs["error"] = f"Deployment timed out after {DEPLOY_TIMEOUT_MINUTES} minutes with no workflow run ID"
                    dep.logs_json = json.dumps(logs)
                    dep.completed_at = now()
                    db.session.commit()
                    DeploymentService._emit_deployment_failed(dep, logs["error"])
                    detail["new_status"] = "failed"
                    detail["reason"] = "timeout_no_run_id"
                    results["failed_timeout"] += 1
                    results["updated"] += 1
                    results["details"].append(detail)
                    logger.info("Deployment %s marked as failed (timeout, no run_id)", dep.deployment_id)
                    continue
                
                # Check if timed out (has run_id but stuck)
                if started_at and started_at < timeout_threshold and run_id:
                    # Check if the run is still running
                    run = DeploymentService._fetch_github_run(gh, owner, repo, run_id)
                    if run:
                        github_status = run.get("status")
                        if github_status not in ("completed",):
                            # Run is still running but deployment timed out
                            dep.status = "failed"
                            logs = json.loads(dep.logs_json or "{}")
                            logs["error"] = f"Deployment timed out after {DEPLOY_TIMEOUT_MINUTES} minutes (run still {github_status})"
                            dep.logs_json = json.dumps(logs)
                            dep.completed_at = now()
                            db.session.commit()
                            DeploymentService._emit_deployment_failed(dep, logs["error"])
                            detail["new_status"] = "failed"
                            detail["reason"] = "timeout_with_run_id"
                            results["failed_timeout"] += 1
                            results["updated"] += 1
                            results["details"].append(detail)
                            logger.info("Deployment %s marked as failed (timeout with run_id)", dep.deployment_id)
                            continue
                    
                if not run_id:
                    detail["reason"] = "no_run_id"
                    results["details"].append(detail)
                    continue
                
                # Poll GitHub for the run status
                run = DeploymentService._fetch_github_run(gh, owner, repo, run_id)
                if not run:
                    # Run not found on GitHub - mark deployment as failed
                    dep.status = "failed"
                    logs = json.loads(dep.logs_json or "{}")
                    logs["error"] = f"Deployment run {run_id} not found on GitHub"
                    dep.logs_json = json.dumps(logs)
                    dep.completed_at = now()
                    db.session.commit()
                    DeploymentService._emit_deployment_failed(dep, logs["error"])
                    detail["new_status"] = "failed"
                    detail["reason"] = "run_not_found"
                    results["failed_poll"] += 1
                    results["updated"] += 1
                    results["details"].append(detail)
                    logger.info("Deployment %s marked as failed (run not found: %s)", dep.deployment_id, run_id)
                    continue
                
                conclusion = run.get("conclusion")
                github_status = run.get("status")
                
                if github_status in ("completed",):
                    new_status = DeploymentService._map_github_conclusion(conclusion or "failure")
                    old_status = dep.status
                    dep.status = new_status
                    
                    if new_status in ("success", "failed", "cancelled"):
                        dep.completed_at = now()
                        if new_status == "success":
                            dep.rollback_available = True
                    
                    # Fetch jobs and build logs
                    try:
                        jobs = gh.get_workflow_jobs(owner, repo, run_id)
                        if jobs:
                            logs = DeploymentService._build_logs_from_jobs(jobs)
                            existing = json.loads(dep.logs_json or "{}")
                            existing["jobs"] = logs
                            dep.logs_json = json.dumps(existing)
                    except Exception as e:
                        logger.warning("Failed to fetch jobs for run %s: %s", run_id, e)
                    
                    db.session.commit()
                    detail["new_status"] = new_status
                    detail["github_conclusion"] = conclusion
                    detail["github_status"] = github_status
                    results["updated"] += 1
                    logger.info("Deployment %s status updated from %s to %s (github: %s/%s)",
                                dep.deployment_id, old_status, new_status, github_status, conclusion)
                else:
                    # Still running
                    detail["github_status"] = github_status
                    detail["reason"] = "still_running"
                
                results["details"].append(detail)
                
            except Exception as e:
                logger.error("Error reconciling deployment %s: %s", dep.deployment_id, e)
                detail["error"] = str(e)
                results["details"].append(detail)
        
        return results

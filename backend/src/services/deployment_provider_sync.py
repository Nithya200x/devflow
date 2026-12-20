import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import RenderDeployment, VercelDeployment, User
from services.deployment_providers import RenderService, VercelService, RenderServiceError, VercelServiceError

logger = logging.getLogger(__name__)


class DeploymentProviderSyncService:
    """Service to sync deployments from Render and Vercel."""
    
    def __init__(self):
        pass
    
    def _rollback_session(self):
        """Roll back the current transaction without detaching ORM objects."""
        try:
            db.session.rollback()
        except Exception:
            pass

    def _close_session(self):
        """Remove the scoped session at the end of a unit of work."""
        try:
            db.session.remove()
        except Exception:
            pass

    def sync_user_deployments(self, username: str, provider: str = "all",
                              limit: int = 20) -> Dict[str, Any]:
        """
        Sync deployments for a user from configured providers.

        Args:
            username: The username to sync for
            provider: "all", "render", or "vercel"
            limit: Max deployments per provider

        Returns:
            Dict with sync results
        """
        try:
            user = User.query.filter_by(username=username).first()
            if not user:
                return {"synced": 0, "errors": 0, "error": "User not found"}

            results = {"synced": 0, "errors": 0, "providers": {}}

            if provider in ("all", "render"):
                render_result = self._sync_render_deployments(user, limit)
                results["synced"] += render_result["synced"]
                results["errors"] += render_result["errors"]
                results["providers"]["render"] = render_result

            if provider in ("all", "vercel"):
                vercel_result = self._sync_vercel_deployments(user, limit)
                results["synced"] += vercel_result["synced"]
                results["errors"] += vercel_result["errors"]
                results["providers"]["vercel"] = vercel_result

            self._close_session()
            return results
        except SQLAlchemyError as e:
            logger.error("Database error in sync_user_deployments: %s", e)
            self._rollback_session()
            self._close_session()
            return {"synced": 0, "errors": 1, "error": "Database error"}
    
    def _sync_render_deployments(self, user: User, limit: int) -> Dict[str, Any]:
        """Sync Render deployments."""
        service = RenderService()
        
        if not service.is_configured():
            return {"synced": 0, "errors": 0, "message": "Render API not configured"}
        
        try:
            result = service.get_deploys(limit=limit)
            
            if "error" in result:
                return {"synced": 0, "errors": 1, "error": result["error"]}
            
            deploys = result.get("deploys", [])
            synced = 0
            errors = 0
            
            for deploy in deploys:
                try:
                    if self._upsert_render_deployment(deploy, user.username):
                        synced += 1
                except Exception as e:
                    logger.warning(f"Failed to upsert Render deploy {deploy.get('id')}: {e}")
                    errors += 1
                    self._rollback_session()
            
            return {"synced": synced, "errors": errors}
            
        except RenderServiceError as e:
            return {"synced": 0, "errors": 1, "error": str(e)}
        except SQLAlchemyError as e:
            logger.error(f"Database error in _sync_render_deployments: {e}")
            self._rollback_session()
            return {"synced": 0, "errors": 1, "error": "Database error"}
        except Exception as e:
            logger.error(f"Render sync failed: {e}")
            self._rollback_session()
            return {"synced": 0, "errors": 1, "error": str(e)}
    
    def _sync_vercel_deployments(self, user: User, limit: int) -> Dict[str, Any]:
        """Sync Vercel deployments."""
        service = VercelService()
        
        if not service.is_configured():
            return {"synced": 0, "errors": 0, "message": "Vercel API not configured"}
        
        try:
            result = service.get_deployments(limit=limit)
            
            if "error" in result:
                return {"synced": 0, "errors": 1, "error": result["error"]}
            
            deployments = result.get("deployments", [])
            synced = 0
            errors = 0
            
            for deploy in deployments:
                try:
                    if self._upsert_vercel_deployment(deploy, user.username):
                        synced += 1
                except Exception as e:
                    logger.warning(f"Failed to upsert Vercel deployment {deploy.get('id')}: {e}")
                    errors += 1
                    self._rollback_session()
            
            return {"synced": synced, "errors": errors}
            
        except VercelServiceError as e:
            return {"synced": 0, "errors": 1, "error": str(e)}
        except SQLAlchemyError as e:
            logger.error(f"Database error in _sync_vercel_deployments: {e}")
            self._rollback_session()
            return {"synced": 0, "errors": 1, "error": "Database error"}
        except Exception as e:
            logger.error(f"Vercel sync failed: {e}")
            self._rollback_session()
            return {"synced": 0, "errors": 1, "error": str(e)}
    
    def _upsert_render_deployment(self, deploy: Dict, synced_by: str) -> bool:
        """Insert or update a Render deployment."""
        deploy_id = deploy.get("id")
        if not deploy_id:
            return False
        
        existing = RenderDeployment.query.filter_by(
            deploy_id=str(deploy_id),
            service_id=deploy.get("serviceId", "")
        ).first()
        
        def parse_render_time(s: str) -> Optional[datetime]:
            if not s:
                return None
            try:
                return datetime.fromisoformat(s.replace("Z", "+00:00"))
            except Exception:
                return None
        
        # Map Render status to our status
        status_map = {
            "created": "created",
            "build_in_progress": "building",
            "update_in_progress": "building",
            "live": "success",
            "failed": "failed",
            "canceled": "cancelled",
        }
        status = status_map.get(deploy.get("status", "").lower(), deploy.get("status", "unknown"))
        
        render_obj = RenderDeployment(
            deploy_id=str(deploy_id),
            service_id=deploy.get("serviceId", ""),
            commit_sha=deploy.get("commit", {}).get("id", "")[:40] if deploy.get("commit") else "",
            commit_message=deploy.get("commit", {}).get("message", "")[:500] if deploy.get("commit") else "",
            branch=deploy.get("commit", {}).get("branch", "") if deploy.get("commit") else "",
            status=status,
            created_by=deploy.get("createdBy", {}).get("name", "") if deploy.get("createdBy") else "",
            created_at=parse_render_time(deploy.get("createdAt")),
            updated_at=parse_render_time(deploy.get("updatedAt")),
            started_at=parse_render_time(deploy.get("startedAt")),
            finished_at=parse_render_time(deploy.get("finishedAt")),
            deploy_url=deploy.get("url", ""),
            dashboard_url=deploy.get("dashboardUrl", ""),
            provider="render",
            synced_by=synced_by,
        )
        
        try:
            if existing:
                existing.status = render_obj.status
                existing.updated_at = render_obj.updated_at
                existing.started_at = render_obj.started_at
                existing.finished_at = render_obj.finished_at
                existing.deploy_url = render_obj.deploy_url
                existing.dashboard_url = render_obj.dashboard_url
                existing.synced_at = datetime.now(timezone.utc)
                existing.synced_by = synced_by
                db.session.commit()
                return True
            else:
                db.session.add(render_obj)
                db.session.commit()
                return True
        except SQLAlchemyError as e:
            logger.error(f"Database error upserting Render deployment {deploy_id}: {e}")
            self._rollback_session()
            return False
    
    def _upsert_vercel_deployment(self, deploy: Dict, synced_by: str) -> bool:
        """Insert or update a Vercel deployment."""
        deployment_id = deploy.get("id")
        if not deployment_id:
            return False
        
        existing = VercelDeployment.query.filter_by(
            deployment_id=str(deployment_id),
            project_id=deploy.get("projectId", "")
        ).first()
        
        def parse_vercel_time(s: str) -> Optional[datetime]:
            if not s:
                return None
            try:
                return datetime.fromisoformat(s.replace("Z", "+00:00"))
            except Exception:
                return None
        
        # Map Vercel status to our status
        status_map = {
            "queued": "queued",
            "building": "building",
            "ready": "success",
            "error": "failed",
            "canceled": "cancelled",
        }
        status = status_map.get(deploy.get("state", "").lower(), deploy.get("state", "unknown"))
        
        # Get commit info
        commit_sha = ""
        commit_message = ""
        branch = ""
        if deploy.get("meta", {}).get("githubCommitSha"):
            commit_sha = deploy["meta"]["githubCommitSha"][:40]
        if deploy.get("meta", {}).get("githubCommitMessage"):
            commit_message = deploy["meta"]["githubCommitMessage"][:500]
        if deploy.get("meta", {}).get("githubCommitRef"):
            branch = deploy["meta"]["githubCommitRef"]
        elif deploy.get("git", {}).get("branch"):
            branch = deploy["git"]["branch"]
        
        creator = ""
        if deploy.get("creator", {}).get("username"):
            creator = deploy["creator"]["username"]
        elif deploy.get("creator", {}).get("email"):
            creator = deploy["creator"]["email"]
        
        vercel_obj = VercelDeployment(
            deployment_id=str(deployment_id),
            project_id=deploy.get("projectId", ""),
            commit_sha=commit_sha,
            commit_message=commit_message,
            branch=branch,
            status=status,
            creator=creator,
            created_at=parse_vercel_time(deploy.get("createdAt")),
            updated_at=parse_vercel_time(deploy.get("updatedAt")),
            ready_at=parse_vercel_time(deploy.get("readyAt")),
            url=deploy.get("url", ""),
            inspector_url=deploy.get("inspectorUrl", ""),
            provider="vercel",
            synced_by=synced_by,
        )
        
        try:
            if existing:
                existing.status = vercel_obj.status
                existing.updated_at = vercel_obj.updated_at
                existing.ready_at = vercel_obj.ready_at
                existing.url = vercel_obj.url
                existing.inspector_url = vercel_obj.inspector_url
                existing.synced_at = datetime.now(timezone.utc)
                existing.synced_by = synced_by
                db.session.commit()
                return True
            else:
                db.session.add(vercel_obj)
                db.session.commit()
                return True
        except SQLAlchemyError as e:
            logger.error(f"Database error upserting Vercel deployment {deployment_id}: {e}")
            self._rollback_session()
            return False
    
    def get_all_deployments(self, username: str, filters: Dict = None,
                            limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Get all deployments (GitHub Actions, Render, Vercel, Kubernetes, Simulated) for a user."""
        try:
            user = User.query.filter_by(username=username).first()
            if not user:
                return {"deployments": [], "total": 0, "error": "User not found"}
            
            # Get connected project repo full names
            from models import ConnectedProject
            projects = ConnectedProject.query.filter_by(connected_by=username, status="active").all()
            repo_full_names = [p.full_name for p in projects]
            
            all_deployments = []
            
            # GitHub Actions workflow runs
            if not filters or filters.get("provider") in (None, "all", "github_actions"):
                from models import GitHubWorkflowRun
                query = GitHubWorkflowRun.query
                if repo_full_names:
                    query = query.filter(GitHubWorkflowRun.repo_full_name.in_(repo_full_names))
                
                if filters:
                    if filters.get("repo"):
                        query = query.filter(GitHubWorkflowRun.repo_full_name == filters["repo"])
                    if filters.get("status"):
                        query = query.filter(GitHubWorkflowRun.status == filters["status"])
                    if filters.get("conclusion"):
                        query = query.filter(GitHubWorkflowRun.conclusion == filters["conclusion"])
                    if filters.get("branch"):
                        query = query.filter(GitHubWorkflowRun.branch == filters["branch"])
                
                runs = query.order_by(GitHubWorkflowRun.created_at.desc()).offset(offset).limit(limit).all()
                for run in runs:
                    all_deployments.append(self._github_run_to_deployment_dict(run))
            
            # Render deployments
            if not filters or filters.get("provider") in (None, "all", "render"):
                query = RenderDeployment.query.filter_by(synced_by=username)
                if filters:
                    if filters.get("status"):
                        query = query.filter(RenderDeployment.status == filters["status"])
                    if filters.get("branch"):
                        query = query.filter(RenderDeployment.branch == filters["branch"])
                
                deployments = query.order_by(RenderDeployment.created_at.desc()).offset(offset).limit(limit).all()
                for dep in deployments:
                    all_deployments.append(self._render_deployment_to_dict(dep))
            
            # Vercel deployments
            if not filters or filters.get("provider") in (None, "all", "vercel"):
                query = VercelDeployment.query.filter_by(synced_by=username)
                if filters:
                    if filters.get("status"):
                        query = query.filter(VercelDeployment.status == filters["status"])
                    if filters.get("branch"):
                        query = query.filter(VercelDeployment.branch == filters["branch"])
                
                deployments = query.order_by(VercelDeployment.created_at.desc()).offset(offset).limit(limit).all()
                for dep in deployments:
                    all_deployments.append(self._vercel_deployment_to_dict(dep))
            
            # Sort all by created_at descending
            all_deployments.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            
            return {
                "deployments": all_deployments[:limit],
                "total": len(all_deployments),
                "limit": limit,
                "offset": offset,
            }
        except SQLAlchemyError as e:
            logger.error(f"Database error in get_all_deployments: {e}")
            self._rollback_session()
            return {"deployments": [], "total": 0, "error": "Database error"}
    
    def _github_run_to_deployment_dict(self, run) -> Dict:
        return {
            "id": f"gh_{run.run_id}",
            "provider": "github_actions",
            "run_id": run.run_id,
            "run_number": run.run_number,
            "repo_owner": run.repo_owner,
            "repo_name": run.repo_name,
            "repo_full_name": run.repo_full_name,
            "workflow_name": run.workflow_name,
            "commit_sha": run.commit_sha[:8] if run.commit_sha else "",
            "commit_message": run.commit_message,
            "branch": run.branch,
            "status": run.status,
            "conclusion": run.conclusion,
            "actor_login": run.actor_login,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "run_started_at": run.run_started_at.isoformat() if run.run_started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "html_url": run.html_url,
            "duration_seconds": self._calculate_github_duration(run),
        }
    
    def _render_deployment_to_dict(self, dep) -> Dict:
        return {
            "id": f"render_{dep.deploy_id}",
            "provider": "render",
            "deploy_id": dep.deploy_id,
            "service_id": dep.service_id,
            "commit_sha": dep.commit_sha[:8] if dep.commit_sha else "",
            "commit_message": dep.commit_message,
            "branch": dep.branch,
            "status": dep.status,
            "created_by": dep.created_by,
            "created_at": dep.created_at.isoformat() if dep.created_at else None,
            "started_at": dep.started_at.isoformat() if dep.started_at else None,
            "finished_at": dep.finished_at.isoformat() if dep.finished_at else None,
            "deploy_url": dep.deploy_url,
            "dashboard_url": dep.dashboard_url,
            "duration_seconds": self._calculate_render_duration(dep),
        }
    
    def _vercel_deployment_to_dict(self, dep) -> Dict:
        return {
            "id": f"vercel_{dep.deployment_id}",
            "provider": "vercel",
            "deployment_id": dep.deployment_id,
            "project_id": dep.project_id,
            "commit_sha": dep.commit_sha[:8] if dep.commit_sha else "",
            "commit_message": dep.commit_message,
            "branch": dep.branch,
            "status": dep.status,
            "creator": dep.creator,
            "created_at": dep.created_at.isoformat() if dep.created_at else None,
            "ready_at": dep.ready_at.isoformat() if dep.ready_at else None,
            "url": dep.url,
            "inspector_url": dep.inspector_url,
            "duration_seconds": self._calculate_vercel_duration(dep),
        }
    
    def _calculate_github_duration(self, run) -> Optional[float]:
        if run.run_started_at and run.completed_at:
            return (run.completed_at - run.run_started_at).total_seconds()
        if run.run_started_at and run.status == "in_progress":
            return (datetime.now(timezone.utc) - run.run_started_at).total_seconds()
        return None
    
    def _calculate_render_duration(self, dep) -> Optional[float]:
        if dep.started_at and dep.finished_at:
            return (dep.finished_at - dep.started_at).total_seconds()
        if dep.started_at and dep.status == "building":
            return (datetime.now(timezone.utc) - dep.started_at).total_seconds()
        return None
    
    def _calculate_vercel_duration(self, dep) -> Optional[float]:
        if dep.created_at and dep.ready_at:
            return (dep.ready_at - dep.created_at).total_seconds()
        if dep.created_at and dep.status == "building":
            return (datetime.now(timezone.utc) - dep.created_at).total_seconds()
        return None


# Global instance
_deployment_provider_sync_service = DeploymentProviderSyncService()


def get_deployment_provider_sync_service() -> DeploymentProviderSyncService:
    return _deployment_provider_sync_service
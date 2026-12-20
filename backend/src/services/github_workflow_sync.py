import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import GitHubWorkflowRun, User, ConnectedProject
from services.github_auth import PATGitHubAuth
from services.github_service import GitHubService
from utils.encryption import decrypt_token

logger = logging.getLogger(__name__)


class GitHubWorkflowSyncService:
    """Service to sync GitHub Actions workflow runs to the database."""

    def __init__(self):
        pass

    def _rollback_session(self):
        """Roll back the current transaction without detaching ORM objects.

        Use this for mid-loop error recovery. Objects remain bound to the
        session so subsequent iterations can still access them. Only call
        db.session.remove() at the end of a complete unit of work.
        """
        try:
            db.session.rollback()
        except Exception:
            pass

    def _close_session(self):
        """Remove the scoped session at the end of a unit of work.

        Rolls back first so a failed/aborted transaction is never left open on a
        session that might be reused, then removes it. Callers must not retain
        ORM objects across this call (they become detached); serialize to plain
        data before closing.
        """
        try:
            db.session.rollback()
        except Exception:
            pass
        try:
            db.session.remove()
        except Exception:
            pass

    def _mark_github_invalid(self, user: User):
        """Mark a user's GitHub integration as requiring reconnection.

        Clears the stored (encrypted) token so the integration is not retried
        with known-invalid credentials. The user reconnects via the existing
        POST /api/v1/github/connect flow. The token value is never logged.
        """
        try:
            user.github_token = ""
            user.github_username = ""
            db.session.commit()
            logger.info(
                "GitHub integration marked invalid for user %s; reconnection required "
                "via POST /api/v1/github/connect",
                user.username,
            )
        except Exception as e:
            db.session.rollback()
            logger.error(
                "Failed to mark GitHub integration invalid for user %s: %s",
                user.username,
                e,
            )

    def sync_user_workflows(self, username: str, per_repo: int = 30,
                            since_days: int = 7) -> Dict[str, Any]:
        """
        Sync workflow runs for all connected repositories of a user.

        Returns dict with stats: synced, errors, repos_processed
        """
        try:
            user = User.query.filter_by(username=username).first()
            if not user or not user.github_token:
                return {"synced": 0, "errors": 0, "repos_processed": 0,
                        "error": "User not found or no GitHub token"}

            # Get connected projects for this user
            projects = ConnectedProject.query.filter_by(
                connected_by=username, status="active"
            ).all()
            if not projects:
                self._close_session()
                return {"synced": 0, "errors": 0, "repos_processed": 0,
                        "message": "No connected repositories"}

            # Decrypt the stored token before using it. The value stored in the
            # DB is encrypted; sending the ciphertext to GitHub yields HTTP 401.
            try:
                token = decrypt_token(user.github_token)
            except Exception as e:
                logger.warning(
                    "Failed to decrypt GitHub token for user %s; marking invalid: %s",
                    username, e,
                )
                self._mark_github_invalid(user)
                self._close_session()
                return {"synced": 0, "errors": 1, "repos_processed": 0,
                        "error": "GitHub token invalid or undecryptable"}

            if not token:
                self._mark_github_invalid(user)
                self._close_session()
                return {"synced": 0, "errors": 1, "repos_processed": 0,
                        "error": "GitHub token empty"}

            auth = PATGitHubAuth(token)
            gh = GitHubService(auth)

            total_synced = 0
            total_errors = 0
            repos_processed = 0

            for project in projects:
                try:
                    synced = self._sync_repo_workflows(
                        gh, project.github_owner, project.github_repo,
                        per_repo, since_days, username
                    )
                    total_synced += synced
                    repos_processed += 1
                except PermissionError:
                    # GitHub returned HTTP 401: the token is invalid or expired.
                    # Mark the integration invalid and stop retrying this user.
                    logger.warning(
                        "GitHub token invalid for user %s (repo %s/%s); marking "
                        "integration for reconnection",
                        username, project.github_owner, project.github_repo,
                    )
                    self._mark_github_invalid(user)
                    total_errors += 1
                    # User token is now empty; no point continuing this sync.
                    break
                except Exception as e:
                    logger.error(
                        "Failed to sync workflows for %s/%s: %s",
                        project.github_owner, project.github_repo, e,
                    )
                    total_errors += 1
                    self._rollback_session()

            self._close_session()

            return {
                "synced": total_synced,
                "errors": total_errors,
                "repos_processed": repos_processed,
            }
        except SQLAlchemyError as e:
            logger.error("Database error in sync_user_workflows: %s", e)
            self._rollback_session()
            self._close_session()
            return {"synced": 0, "errors": 1, "repos_processed": 0,
                    "error": "Database error"}

    def _sync_repo_workflows(self, gh: GitHubService, owner: str, repo: str,
                             per_repo: int, since_days: int, synced_by: str) -> int:
        """Sync workflow runs for a single repository.

        PermissionError (HTTP 401) is NOT caught here so the caller can mark
        the integration invalid and stop retrying.
        """

        # Calculate since date
        since_date = datetime.now(timezone.utc)
        since_date = since_date.replace(day=since_date.day - since_days)
        since_str = since_date.isoformat()

        runs = gh.get_workflow_runs(owner, repo, per_page=per_repo,
                                    created_after=since_str)

        synced_count = 0
        for run_data in runs:
            try:
                if self._upsert_workflow_run(run_data, owner, repo, synced_by):
                    synced_count += 1
            except Exception as e:
                logger.warning("Failed to upsert workflow run %s: %s",
                               run_data.get("id"), e)
                self._rollback_session()

        return synced_count

    def _upsert_workflow_run(self, run_data: Dict, owner: str, repo: str,
                             synced_by: str) -> bool:
        """Insert or update a workflow run. Returns True if new/updated."""
        run_id = run_data.get("id")
        if not run_id:
            return False

        # Check if exists
        existing = GitHubWorkflowRun.query.filter_by(
            run_id=run_id,
            repo_owner=owner,
            repo_name=repo
        ).first()

        # Parse timestamps
        def parse_github_time(s: str) -> Optional[datetime]:
            if not s:
                return None
            try:
                return datetime.fromisoformat(s.replace("Z", "+00:00"))
            except Exception:
                return None

        # Build workflow run object
        run_obj = GitHubWorkflowRun(
            run_id=run_id,
            run_number=run_data.get("run_number", 0),
            run_attempt=run_data.get("run_attempt", 1),
            repo_owner=owner,
            repo_name=repo,
            repo_full_name=run_data.get("repository", {}).get(
                "full_name", f"{owner}/{repo}"),
            workflow_name=run_data.get("name", ""),
            workflow_id=run_data.get("workflow_id", 0),
            commit_sha=run_data.get("head_sha", ""),
            commit_message=run_data.get("head_commit", {}).get(
                "message", "")[:500] if run_data.get("head_commit") else "",
            branch=run_data.get("head_branch", ""),
            status=run_data.get("status", "unknown"),
            conclusion=run_data.get("conclusion"),
            actor_login=run_data.get("actor", {}).get("login", "") if run_data.get("actor") else "",
            actor_avatar_url=run_data.get("actor", {}).get("avatar_url", "") if run_data.get("actor") else "",
            created_at=parse_github_time(run_data.get("created_at")),
            updated_at=parse_github_time(run_data.get("updated_at")),
            run_started_at=parse_github_time(run_data.get("run_started_at")),
            completed_at=parse_github_time(run_data.get("completed_at")),
            html_url=run_data.get("html_url", ""),
            jobs_url=run_data.get("jobs_url", ""),
            logs_url=run_data.get("logs_url", ""),
            provider="github_actions",
            synced_by=synced_by,
        )

        try:
            if existing:
                # Update existing
                existing.run_number = run_obj.run_number
                existing.run_attempt = run_obj.run_attempt
                existing.workflow_name = run_obj.workflow_name
                existing.workflow_id = run_obj.workflow_id
                existing.commit_sha = run_obj.commit_sha
                existing.commit_message = run_obj.commit_message
                existing.branch = run_obj.branch
                existing.status = run_obj.status
                existing.conclusion = run_obj.conclusion
                existing.actor_login = run_obj.actor_login
                existing.actor_avatar_url = run_obj.actor_avatar_url
                existing.updated_at = run_obj.updated_at
                existing.run_started_at = run_obj.run_started_at
                existing.completed_at = run_obj.completed_at
                existing.html_url = run_obj.html_url
                existing.jobs_url = run_obj.jobs_url
                existing.logs_url = run_obj.logs_url
                existing.synced_at = datetime.now(timezone.utc)
                existing.synced_by = synced_by
                db.session.commit()
                return True
            else:
                # Insert new
                db.session.add(run_obj)
                db.session.commit()
                return True
        except SQLAlchemyError as e:
            logger.error("Database error upserting workflow run %s: %s", run_id, e)
            self._rollback_session()
            return False

    def get_workflow_runs(self, username: str, filters: Dict = None,
                          limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Get workflow runs for a user's connected repositories."""
        try:
            user = User.query.filter_by(username=username).first()
            if not user:
                return {"runs": [], "total": 0, "error": "User not found"}

            # Get connected project repo full names
            projects = ConnectedProject.query.filter_by(
                connected_by=username, status="active"
            ).all()
            repo_full_names = [p.full_name for p in projects]

            if not repo_full_names:
                self._close_session()
                return {"runs": [], "total": 0}

            query = GitHubWorkflowRun.query.filter(
                GitHubWorkflowRun.repo_full_name.in_(repo_full_names)
            )

            # Apply filters
            if filters:
                if filters.get("repo"):
                    query = query.filter(GitHubWorkflowRun.repo_full_name == filters["repo"])
                if filters.get("status"):
                    query = query.filter(GitHubWorkflowRun.status == filters["status"])
                if filters.get("conclusion"):
                    query = query.filter(GitHubWorkflowRun.conclusion == filters["conclusion"])
                if filters.get("branch"):
                    query = query.filter(GitHubWorkflowRun.branch == filters["branch"])
                if filters.get("provider"):
                    query = query.filter(GitHubWorkflowRun.provider == filters["provider"])
                if filters.get("since"):
                    try:
                        since_dt = datetime.fromisoformat(
                            filters["since"].replace("Z", "+00:00"))
                        query = query.filter(
                            GitHubWorkflowRun.created_at >= since_dt)
                    except Exception:
                        pass

            total = query.count()

            runs = query.order_by(
                GitHubWorkflowRun.created_at.desc()).offset(offset).limit(limit).all()

            # Serialize ORM objects to plain data BEFORE closing the session,
            # otherwise the instances become detached and attribute access
            # raises "Instance is not bound to a Session".
            run_dicts = [self._run_to_dict(r) for r in runs]

            self._close_session()

            return {
                "runs": run_dicts,
                "total": total,
                "limit": limit,
                "offset": offset,
            }
        except SQLAlchemyError as e:
            logger.error("Database error in get_workflow_runs: %s", e)
            self._rollback_session()
            self._close_session()
            return {"runs": [], "total": 0, "error": "Database error"}

    def _run_to_dict(self, run: GitHubWorkflowRun) -> Dict:
        return {
            "id": run.id,
            "run_id": run.run_id,
            "run_number": run.run_number,
            "run_attempt": run.run_attempt,
            "repo_owner": run.repo_owner,
            "repo_name": run.repo_name,
            "repo_full_name": run.repo_full_name,
            "workflow_name": run.workflow_name,
            "workflow_id": run.workflow_id,
            "commit_sha": run.commit_sha,
            "commit_message": run.commit_message,
            "branch": run.branch,
            "status": run.status,
            "conclusion": run.conclusion,
            "actor_login": run.actor_login,
            "actor_avatar_url": run.actor_avatar_url,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "updated_at": run.updated_at.isoformat() if run.updated_at else None,
            "run_started_at": run.run_started_at.isoformat() if run.run_started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "html_url": run.html_url,
            "jobs_url": run.jobs_url,
            "logs_url": run.logs_url,
            "provider": run.provider,
            "synced_at": run.synced_at.isoformat() if run.synced_at else None,
            "synced_by": run.synced_by,
            "duration_seconds": self._calculate_duration(run),
        }

    def _calculate_duration(self, run: GitHubWorkflowRun) -> Optional[float]:
        if run.run_started_at and run.completed_at:
            return (run.completed_at - run.run_started_at).total_seconds()
        if run.run_started_at and run.status == "in_progress":
            return (datetime.now(timezone.utc) - run.run_started_at).total_seconds()
        return None

    def get_repos_for_user(self, username: str) -> List[Dict]:
        """Get list of repositories with workflow runs for a user."""
        try:
            user = User.query.filter_by(username=username).first()
            if not user:
                return []

            projects = ConnectedProject.query.filter_by(
                connected_by=username, status="active"
            ).all()

            repos = []
            for p in projects:
                # Get workflow count
                count = GitHubWorkflowRun.query.filter_by(
                    repo_owner=p.github_owner,
                    repo_name=p.github_repo
                ).count()

                repos.append({
                    "owner": p.github_owner,
                    "name": p.github_repo,
                    "full_name": p.full_name,
                    "workflow_count": count,
                })

            self._close_session()
            return repos
        except SQLAlchemyError as e:
            logger.error("Database error in get_repos_for_user: %s", e)
            self._rollback_session()
            self._close_session()
            return []


# Global instance
_github_workflow_sync_service = GitHubWorkflowSyncService()


def get_github_workflow_sync_service() -> GitHubWorkflowSyncService:
    return _github_workflow_sync_service

"""Repository evidence collection for AI-powered repository analysis.

Collects real evidence from connected managed repositories using the
existing GitHub services. Does not introduce any new AI provider —
reuses the existing Groq provider (via AIService) with heuristic fallback.

All collected evidence is treated as untrusted data and passed through
secret redaction before being sent to the AI provider.
"""

import logging
from typing import Any, Dict, Optional

from services.github_status import get_github_service
from services.github_actions_service import GitHubActionsService
from utils.redaction import redact_dict
from utils.time import now, to_iso

logger = logging.getLogger(__name__)


class RepositoryEvidenceCollector:
    """Collects real repository evidence for AI analysis.

    Evidence sources:
      * GitHub repository metadata (branches, languages, topics, contributors)
      * Recent commits and pull requests
      * GitHub Actions workflow runs (failures, errors)
      * Workflow run logs (for failed runs)
      * Deployment records (failed deployments)
      * Incidents (open application errors/incidents)
    """

    def __init__(self, username: Optional[str] = None):
        self.username = username

    def _get_github_service(self):
        return get_github_service(self.username)

    def _get_actions_service(self):
        """Build a GitHubActionsService using the same token resolution."""
        from services.github_status import get_github_token_for_user
        from services.github_auth import PATGitHubAuth

        token, _ = get_github_token_for_user(self.username)
        if not token:
            return None
        return GitHubActionsService(PATGitHubAuth(token=token))

    def collect(self, owner: str, repo: str) -> Dict[str, Any]:
        """Collect all available evidence for a repository.

        Returns a dict with evidence grouped by source. Missing/unavailable
        sources are reported with status info rather than raising.
        """
        svc = self._get_github_service()
        actions = self._get_actions_service()

        evidence: Dict[str, Any] = {
            "repository": {"owner": owner, "repo": repo, "full_name": f"{owner}/{repo}"},
            "collected_at": to_iso(now()),
            "sources": {},
        }

        # --- GitHub repo metadata ---
        try:
            repo_info = svc.get_repo(owner, repo) if svc else {}
            evidence["sources"]["github_repo"] = {
                "source": "github",
                "evidence_type": "repository_metadata",
                "status": "ok" if repo_info else "unavailable",
                "data": redact_dict(repo_info) if isinstance(repo_info, dict) else repo_info,
            }
        except Exception as e:
            logger.warning("Failed to collect repo metadata for %s/%s: %s", owner, repo, e)
            evidence["sources"]["github_repo"] = {
                "source": "github",
                "evidence_type": "repository_metadata",
                "status": "error",
                "message": str(e)[:200],
                "data": {},
            }

        # --- Branches ---
        try:
            branches = svc.get_branches(owner, repo) if svc else []
            evidence["sources"]["branches"] = {
                "source": "github",
                "evidence_type": "branches",
                "status": "ok",
                "data": redact_dict(branches),
            }
        except Exception as e:
            logger.warning("Failed to collect branches for %s/%s: %s", owner, repo, e)
            evidence["sources"]["branches"] = {
                "source": "github",
                "evidence_type": "branches",
                "status": "error",
                "message": str(e)[:200],
                "data": [],
            }

        # --- Recent commits ---
        try:
            commits = svc.get_commits(owner, repo, per_page=10) if svc else []
            evidence["sources"]["commits"] = {
                "source": "github",
                "evidence_type": "recent_commits",
                "status": "ok",
                "data": redact_dict(commits),
            }
        except Exception as e:
            logger.warning("Failed to collect commits for %s/%s: %s", owner, repo, e)
            evidence["sources"]["commits"] = {
                "source": "github",
                "evidence_type": "recent_commits",
                "status": "error",
                "message": str(e)[:200],
                "data": [],
            }

        # --- Pull requests ---
        try:
            prs = svc.get_pull_requests(owner, repo, state="all", per_page=10) if svc else []
            evidence["sources"]["pull_requests"] = {
                "source": "github",
                "evidence_type": "pull_requests",
                "status": "ok",
                "data": redact_dict(prs),
            }
        except Exception as e:
            logger.warning("Failed to collect PRs for %s/%s: %s", owner, repo, e)
            evidence["sources"]["pull_requests"] = {
                "source": "github",
                "evidence_type": "pull_requests",
                "status": "error",
                "message": str(e)[:200],
                "data": [],
            }

        # --- GitHub Actions workflow runs (failures) ---
        try:
            runs = svc.get_workflow_runs(owner, repo, per_page=20) if svc else []
            failed_runs = [r for r in runs if r.get("conclusion") in ("failure", "cancelled", "timed_out")]
            evidence["sources"]["workflow_runs"] = {
                "source": "github_actions",
                "evidence_type": "workflow_runs",
                "status": "ok",
                "data": {
                    "total_runs": len(runs),
                    "failed_runs": len(failed_runs),
                    "runs": redact_dict(runs),
                    "failed_runs_detail": redact_dict(failed_runs),
                },
            }
        except Exception as e:
            logger.warning("Failed to collect workflow runs for %s/%s: %s", owner, repo, e)
            evidence["sources"]["workflow_runs"] = {
                "source": "github_actions",
                "evidence_type": "workflow_runs",
                "status": "error",
                "message": str(e)[:200],
                "data": {"total_runs": 0, "failed_runs": 0, "runs": [], "failed_runs_detail": []},
            }

        # --- Workflow job details + logs for failed runs ---
        failed_run_logs = []
        if actions:
            for run in (evidence["sources"].get("workflow_runs", {}).get("data", {}).get("failed_runs_detail", []) or [])[:3]:
                run_id = run.get("id")
                if not run_id:
                    continue
                try:
                    jobs = actions.get_workflow_jobs(owner, repo, run_id)
                    failed_jobs = [j for j in jobs if j.get("conclusion") in ("failure", "cancelled", "timed_out")]
                    for job in failed_jobs:
                        for step in (job.get("steps") or []):
                            if step.get("conclusion") in ("failure", "cancelled", "timed_out"):
                                failed_run_logs.append({
                                    "run_id": run_id,
                                    "job_name": job.get("name"),
                                    "step_name": step.get("name"),
                                    "step_number": step.get("number"),
                                    "conclusion": step.get("conclusion"),
                                    "started_at": step.get("started_at"),
                                    "completed_at": step.get("completed_at"),
                                })
                except Exception as e:
                    logger.warning("Failed to collect jobs for run %s: %s", run_id, e)

        if failed_run_logs:
            evidence["sources"]["workflow_failures"] = {
                "source": "github_actions",
                "evidence_type": "workflow_failure_steps",
                "status": "ok",
                "data": redact_dict(failed_run_logs),
            }

        # --- Deployments from DB ---
        try:
            from extensions import db
            from models import Deployment
            failed_deployments = (
                db.session.query(Deployment)
                .filter_by(repository=f"{owner}/{repo}")
                .filter(Deployment.status.in_(["failed", "error", "rollback"]))
                .order_by(Deployment.created_at.desc())
                .limit(10)
                .all()
            )
            evidence["sources"]["deployments"] = {
                "source": "deployment_service",
                "evidence_type": "failed_deployments",
                "status": "ok",
                "data": redact_dict([
                    {
                        "deployment_id": d.deployment_id,
                        "branch": d.branch,
                        "environment": d.environment,
                        "status": d.status,
                        "commit_sha": d.commit_sha,
                        "commit_message": d.commit_message,
                        "created_at": to_iso(d.created_at) if d.created_at else None,
                        "workflow_run_id": d.workflow_run_id,
                    }
                    for d in failed_deployments
                ]),
            }
        except Exception as e:
            logger.warning("Failed to collect deployments for %s/%s: %s", owner, repo, e)
            evidence["sources"]["deployments"] = {
                "source": "deployment_service",
                "evidence_type": "failed_deployments",
                "status": "error",
                "message": str(e)[:200],
                "data": [],
            }

        # --- Incidents from orchestration ---
        try:
            from orchestration.services.orchestration_service import get_orchestrator
            svc_orch = get_orchestrator()
            incidents = svc_orch.get_all_incidents()
            repo_incidents = [
                i for i in incidents
                if i.repository == f"{owner}/{repo}" or i.repository == repo
            ]
            evidence["sources"]["incidents"] = {
                "source": "orchestration",
                "evidence_type": "incidents",
                "status": "ok",
                "data": redact_dict([
                    {
                        "incident_id": i.incident_id,
                        "summary": i.summary,
                        "severity": i.severity,
                        "status": i.status,
                        "category": i.category,
                        "root_cause": i.root_cause,
                        "created_at": to_iso(i.created_at) if i.created_at else None,
                    }
                    for i in repo_incidents
                ]),
            }
        except Exception as e:
            logger.warning("Failed to collect incidents for %s/%s: %s", owner, repo, e)
            evidence["sources"]["incidents"] = {
                "source": "orchestration",
                "evidence_type": "incidents",
                "status": "error",
                "message": str(e)[:200],
                "data": [],
            }

        # --- Languages and topics (dependency/config hints) ---
        try:
            languages = svc.get_languages(owner, repo) if svc else {}
            evidence["sources"]["languages"] = {
                "source": "github",
                "evidence_type": "languages",
                "status": "ok",
                "data": redact_dict(languages),
            }
        except Exception as e:
            evidence["sources"]["languages"] = {
                "source": "github",
                "evidence_type": "languages",
                "status": "error",
                "message": str(e)[:200],
                "data": {},
            }

        try:
            topics = svc.get_topics(owner, repo) if svc else []
            evidence["sources"]["topics"] = {
                "source": "github",
                "evidence_type": "topics",
                "status": "ok",
                "data": redact_dict(topics),
            }
        except Exception as e:
            evidence["sources"]["topics"] = {
                "source": "github",
                "evidence_type": "topics",
                "status": "error",
                "message": str(e)[:200],
                "data": [],
            }

        # Redact the whole evidence structure as a final safety net
        evidence = redact_dict(evidence)
        return evidence

    def has_evidence(self, evidence: Dict[str, Any]) -> bool:
        """Return True if there is meaningful evidence to analyze."""
        sources = evidence.get("sources", {})
        # GitHub repo metadata available
        if sources.get("github_repo", {}).get("status") == "ok":
            return True
        # Workflow failures present
        if sources.get("workflow_runs", {}).get("data", {}).get("failed_runs", 0) > 0:
            return True
        # Failed deployments
        if len(sources.get("deployments", {}).get("data", [])) > 0:
            return True
        # Open incidents
        if len(sources.get("incidents", {}).get("data", [])) > 0:
            return True
        # Recent commits/PRs
        if len(sources.get("commits", {}).get("data", [])) > 0:
            return True
        if len(sources.get("pull_requests", {}).get("data", [])) > 0:
            return True
        return False

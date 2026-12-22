"""Repository analyzer: collects evidence and runs AI analysis per repository.

Reuses the existing Groq AI provider (via AIService) with heuristic fallback.
No new AI provider is introduced. All evidence is redacted before being sent
to the AI provider. AI recommendations never modify repository files, push
commits, or execute destructive commands.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, List, Optional

from extensions import db
from orchestration.ai.factory import create_ai_provider
from orchestration.ai.heuristic import ENGINE_NAME
from orchestration.ai.repository_evidence import RepositoryEvidenceCollector
from orchestration.ai.repository_prompts import (
    PROMPT_VERSION as REPO_PROMPT_VERSION,
    SYSTEM_PROMPT as REPO_SYSTEM_PROMPT,
    build_repository_analysis_prompt,
)
from orchestration.models.event_store import AIAnalysisStore
from utils.time import now, to_iso

logger = logging.getLogger(__name__)


def _empty_analysis_result(repository: str, reason: str) -> Dict[str, Any]:
    return {
        "repository": repository,
        "problems": [],
        "summary": reason,
        "confidence": 0.0,
        "evidence_sources": {},
        "analysis_timestamp": to_iso(now()),
        "analysis_source": "devflow-ai-repository-analysis",
        "prompt_version": REPO_PROMPT_VERSION,
    }


def _parse_problems(result: Dict[str, Any], repository: str) -> List[Dict[str, Any]]:
    """Normalize the AI/heuristic result into a list of problem dicts."""
    problems = result.get("problems", [])
    if not isinstance(problems, list):
        problems = []
    normalized = []
    for p in problems:
        if not isinstance(p, dict):
            continue
        normalized.append({
            "repository": p.get("repository", repository),
            "problem_title": p.get("problem_title", "Unclassified problem"),
            "severity": p.get("severity", "medium"),
            "error_message": p.get("error_message", ""),
            "probable_root_cause": p.get("probable_root_cause", ""),
            "recommended_solution": p.get("recommended_solution", ""),
            "remediation_steps": p.get("remediation_steps", []) if isinstance(p.get("remediation_steps"), list) else [],
            "file_path": p.get("file_path", ""),
            "suggested_code_correction": p.get("suggested_code_correction", ""),
            "analysis_timestamp": p.get("analysis_timestamp", to_iso(now())),
            "analysis_source": p.get("analysis_source", "devflow-ai-repository-analysis"),
            "confidence": float(p.get("confidence", 0.5)),
        })
    return normalized


class RepositoryAnalyzer:
    """Analyzes a single connected repository using collected evidence."""

    def __init__(self):
        self._provider = None
        self._lock = threading.Lock()

    def _get_provider(self):
        if self._provider is None:
            self._provider = create_ai_provider()
        return self._provider

    def analyze_repository(self, owner: str, repo: str, username: Optional[str] = None) -> Dict[str, Any]:
        """Collect evidence and run AI analysis for a repository.

        Returns a dict with problems, summary, confidence, evidence_sources,
        analysis_timestamp, analysis_source, prompt_version.
        """
        repository = f"{owner}/{repo}"
        start = time.monotonic()

        # Collect evidence
        collector = RepositoryEvidenceCollector(username=username)
        evidence = collector.collect(owner, repo)

        if not collector.has_evidence(evidence):
            return _empty_analysis_result(repository, "Insufficient evidence to perform repository analysis. Connect the repository and ensure workflow runs, deployments, or incidents exist.")

        provider = self._get_provider()
        provider_name = provider.name() if provider else "heuristic"

        # Build prompt
        prompt = build_repository_analysis_prompt(repository, evidence)

        # Extract a flat list of evidence items for the heuristic fallback
        evidence_items = []
        for src_name, src in evidence.get("sources", {}).items():
            if isinstance(src.get("data"), list):
                evidence_items.extend(src["data"])
            elif isinstance(src.get("data"), dict):
                evidence_items.append(src["data"])

        result: Optional[Dict[str, Any]] = None

        if provider:
            try:
                llm_result = provider.analyze(prompt, system_prompt=REPO_SYSTEM_PROMPT)
                duration = time.monotonic() - start
                if llm_result and "error" not in llm_result:
                    result = llm_result
                    result["_engine"] = provider_name
                    result["_duration"] = duration
                    logger.info("Repository AI analysis succeeded for %s (provider: %s)", repository, provider_name)
                else:
                    logger.warning("AI provider returned no useful result for %s: %s", repository, llm_result)
            except Exception as e:
                duration = time.monotonic() - start
                logger.warning("AI provider failed for %s (%s) — falling back to heuristic", repository, e, exc_info=True)

        if result is None:
            # Heuristic fallback
            fallback = self._heuristic_analyze(repository, evidence, evidence_items)
            result = fallback
            result["_engine"] = ENGINE_NAME
            result["_duration"] = time.monotonic() - start
            logger.info("Repository heuristic analysis for %s", repository)

        # Normalize problems
        problems = _parse_problems(result, repository)
        confidence = result.get("confidence", 0.0)
        if isinstance(confidence, str):
            try:
                confidence = float(confidence)
            except Exception:
                confidence = 0.5

        output = {
            "repository": repository,
            "problems": problems,
            "summary": result.get("summary", f"Analysis complete for {repository} ({len(problems)} problem(s) detected)."),
            "confidence": confidence,
            "evidence_sources": result.get("evidence_sources", {
                k: (v.get("status") if isinstance(v, dict) else "unknown")
                for k, v in evidence.get("sources", {}).items()
            }),
            "analysis_timestamp": to_iso(now()),
            "analysis_source": "devflow-ai-repository-analysis",
            "prompt_version": REPO_PROMPT_VERSION,
            "_engine": result.get("_engine", "unknown"),
            "_duration": result.get("_duration", 0.0),
        }
        return output

    def _heuristic_analyze(self, repository: str, evidence: Dict[str, Any], evidence_items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Deterministic heuristic analysis when the LLM provider is unavailable.

        Detects problems from evidence without calling any AI provider.
        """
        problems: List[Dict[str, Any]] = []
        sources = evidence.get("sources", {})

        # --- Workflow failures ---
        wr = sources.get("workflow_runs", {})
        if wr.get("status") == "ok":
            data = wr.get("data", {})
            for run in (data.get("failed_runs_detail") or [])[:5]:
                problems.append({
                    "repository": repository,
                    "problem_title": f"GitHub Actions workflow failure: {run.get('name', 'unknown workflow')}",
                    "severity": "high",
                    "error_message": f"Workflow run #{run.get('run_number', '?')} on branch {run.get('head_branch', '?')} concluded with {run.get('conclusion', 'failure')}. Event: {run.get('event', 'unknown')}.",
                    "probable_root_cause": "A GitHub Actions workflow run failed or was cancelled/timed out.",
                    "recommended_solution": "Review the workflow run logs and failed job steps to identify the failing step, then fix the underlying issue.",
                    "remediation_steps": [
                        f"Open the workflow run in GitHub: {run.get('html_url', '')}",
                        "Inspect the failed job and step logs for the error message.",
                        "Fix the underlying code, configuration, or dependency issue.",
                        "Re-run the workflow to verify the fix.",
                    ],
                    "file_path": "",
                    "suggested_code_correction": "",
                    "analysis_timestamp": to_iso(now()),
                    "analysis_source": "devflow-ai-repository-analysis",
                    "confidence": 0.7,
                })

        # --- Failure steps with step-level details ---
        wf = sources.get("workflow_failures", {})
        if wf.get("status") == "ok":
            for item in (wf.get("data") or [])[:5]:
                problems.append({
                    "repository": repository,
                    "problem_title": f"Failed workflow step: {item.get('step_name', 'unknown step')} (job: {item.get('job_name', 'unknown job')})",
                    "severity": "medium",
                    "error_message": f"Step '{item.get('step_name', 'unknown')}' in job '{item.get('job_name', 'unknown')}' concluded with {item.get('conclusion', 'failure')} in run #{item.get('run_id', '?')}.",
                    "probable_root_cause": "A workflow job step failed during execution.",
                    "recommended_solution": "Review the step's log output to determine the failure cause and apply the appropriate fix.",
                    "remediation_steps": [
                        "Open the workflow run logs in GitHub.",
                        f"Locate job '{item.get('job_name', 'unknown')}' and step '{item.get('step_name', 'unknown')}'.",
                        "Read the error output from the step log.",
                        "Apply the fix and re-run the workflow.",
                    ],
                    "file_path": "",
                    "suggested_code_correction": "",
                    "analysis_timestamp": to_iso(now()),
                    "analysis_source": "devflow-ai-repository-analysis",
                    "confidence": 0.6,
                })

        # --- Failed deployments ---
        dep = sources.get("deployments", {})
        if dep.get("status") == "ok":
            for d in (dep.get("data") or [])[:5]:
                problems.append({
                    "repository": repository,
                    "problem_title": f"Failed deployment: {d.get('deployment_id', 'unknown deployment')}",
                    "severity": "high",
                    "error_message": f"Deployment {d.get('deployment_id', '?')} to environment {d.get('environment', '?')} on branch {d.get('branch', '?')} has status {d.get('status', 'failed')}. Commit {d.get('commit_sha', '?')[:7] if d.get('commit_sha') else '?'}: {d.get('commit_message', '')[:200]}",
                    "probable_root_cause": "A deployment to a target environment did not complete successfully.",
                    "recommended_solution": "Investigate the deployment logs and linked workflow run to identify the failure cause.",
                    "remediation_steps": [
                        "Review deployment logs for error details.",
                        f"Check linked workflow run {d.get('workflow_run_id', 'N/A')} if available.",
                        "Roll back or roll forward as appropriate.",
                        "Re-deploy after verifying the fix.",
                    ],
                    "file_path": "",
                    "suggested_code_correction": "",
                    "analysis_timestamp": to_iso(now()),
                    "analysis_source": "devflow-ai-repository-analysis",
                    "confidence": 0.75,
                })

        # --- Open incidents ---
        inc = sources.get("incidents", {})
        if inc.get("status") == "ok":
            for i in (inc.get("data") or [])[:5]:
                sev = i.get("severity", "medium")
                problems.append({
                    "repository": repository,
                    "problem_title": f"Open incident: {i.get('summary', 'untitled incident')}",
                    "severity": sev if sev in ("low", "medium", "high", "critical") else "medium",
                    "error_message": f"Incident {i.get('incident_id', '?')}: {i.get('summary', '')} (category: {i.get('category', 'unknown')}, status: {i.get('status', 'open')}).",
                    "probable_root_cause": i.get("root_cause", "Root cause not yet determined."),
                    "recommended_solution": "Follow the incident's root cause and recommended remediation steps.",
                    "remediation_steps": [
                        "Review the incident timeline and evidence.",
                        "Apply the documented root-cause fix.",
                        "Resolve the incident once verified.",
                    ],
                    "file_path": "",
                    "suggested_code_correction": "",
                    "analysis_timestamp": to_iso(now()),
                    "analysis_source": "devflow-ai-repository-analysis",
                    "confidence": 0.6,
                })

        # --- Evidence source status ---
        evidence_sources = {}
        for name, src in sources.items():
            evidence_sources[name] = src.get("status", "unknown")

        summary = (
            f"No actionable problems detected for {repository} based on available evidence."
            if not problems
            else f"{len(problems)} problem(s) detected for {repository}."
        )

        return {
            "problems": problems,
            "summary": summary,
            "confidence": 0.65 if problems else 0.4,
            "evidence_sources": evidence_sources,
            "engine": ENGINE_NAME,
        }


# Module-level singleton
_analyzer_instance = None
_analyzer_lock = threading.Lock()


def get_repository_analyzer() -> RepositoryAnalyzer:
    global _analyzer_instance
    with _analyzer_lock:
        if _analyzer_instance is None:
            _analyzer_instance = RepositoryAnalyzer()
        return _analyzer_instance


def analyze_and_store(owner: str, repo: str, project_id: int, username: Optional[str] = None) -> Dict[str, Any]:
    """Analyze a repository and store the result in the AI analysis table.

    Returns the analysis output dict (with internal _engine/_duration stripped).
    """
    repository = f"{owner}/{repo}"
    analyzer = get_repository_analyzer()
    output = analyzer.analyze_repository(owner, repo, username=username)

    # Store in AIAnalysisStore so it appears in the analysis list
    try:
        engine = output.pop("_engine", "unknown")
        output.pop("_duration", None)
        record = AIAnalysisStore(
            project_id=project_id,
            incident_id=f"REPO-{owner}-{repo}-{int(now().timestamp())}",
            summary=output.get("summary", ""),
            root_cause=" | ".join(p.get("probable_root_cause", "") for p in output.get("problems", []))[:500],
            confidence=output.get("confidence", 0.0),
            severity="high" if any(p.get("severity") == "critical" for p in output.get("problems", [])) else (
                "high" if any(p.get("severity") == "high" for p in output.get("problems", [])) else (
                    "medium" if output.get("problems") else "low"
                )
            ),
            affected_components_json=json.dumps([p.get("repository", repository) for p in output.get("problems", [])]),
            possible_causes_json=json.dumps([p.get("probable_root_cause", "") for p in output.get("problems", [])]),
            suggested_fixes_json=json.dumps([p.get("recommended_solution", "") for p in output.get("problems", [])]),
            preventive_actions_json=json.dumps([]),
            similar_patterns_json=json.dumps([]),
            risk_assessment=output.get("summary", ""),
            estimated_resolution_time="",
            requires_human=False,
            provider=engine,
            model="repository-analysis",
            prompt_version=REPO_PROMPT_VERSION,
            analyzed_at=now(),
        )
        db.session.add(record)
        db.session.commit()
        logger.info("Repository analysis stored for %s (project_id=%s)", repository, project_id)
    except Exception as e:
        db.session.rollback()
        logger.error("Failed to store repository analysis: %s", e)

    return output

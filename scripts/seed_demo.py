#!/usr/bin/env python3
"""
Seed demo data for DevFlow.

Creates:
- Demo user and project
- 8 deployments over 7 days (mix of success/failed, dev/staging/prod, with logs)
- Incidents for failed deployments
- Analytics rows

Usage:
    python scripts/seed_demo.py              # Local SQLite (default)
    python scripts/seed_demo.py --force      # Remote DB (requires --force)
    DATABASE_URL=postgresql://... python scripts/seed_demo.py --force
"""
import os
import sys
import argparse
import re
from datetime import datetime, timedelta, timezone
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend", "src"))

from app import create_app
from extensions import db
from models import Project, User, Deployment, Incident


def mask_db_url(url: str) -> str:
    """Mask password in database URL for logging."""
    return re.sub(r'://([^:]+):([^@]+)@', r'://\1:***@', url)


def create_demo_deployments(app):
    """Create 8 demo deployments over 7 days."""
    with app.app_context():
        user = User.query.filter_by(username="demo").first()
        project = Project.query.filter_by(name="Demo Project").first()
        
        if not user or not project:
            print("Demo user/project not found. Run without --force first to create them.")
            return

        base_time = datetime.now(timezone.utc) - timedelta(days=7)
        
        demo_deployments = [
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_001",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
                "branch": "main",
                "environment": "dev",
                "status": "success",
                "workflow_run_id": 10001,
                "started_at": base_time + timedelta(days=0, hours=2),
                "completed_at": base_time + timedelta(days=0, hours=2, minutes=15),
                "triggered_by": "demo",
                "rollback_available": True,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 30, "message": "Checked out commit a1b2c3d"},
                        {"stage": "build", "status": "success", "duration": 420, "message": "Docker image built: demo/app:v1.0.0"},
                        {"stage": "test", "status": "success", "duration": 180, "message": "All tests passed (42 tests)"},
                        {"stage": "deploy", "status": "success", "duration": 120, "message": "Deployed to dev namespace"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10001"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=0, hours=2),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_002",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3",
                "branch": "main",
                "environment": "staging",
                "status": "success",
                "workflow_run_id": 10002,
                "started_at": base_time + timedelta(days=1, hours=10),
                "completed_at": base_time + timedelta(days=1, hours=10, minutes=20),
                "triggered_by": "demo",
                "rollback_available": True,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 25, "message": "Checked out commit b2c3d4e"},
                        {"stage": "build", "status": "success", "duration": 380, "message": "Docker image built: demo/app:v1.0.1"},
                        {"stage": "test", "status": "success", "duration": 200, "message": "All tests passed (45 tests)"},
                        {"stage": "deploy", "status": "success", "duration": 150, "message": "Deployed to staging namespace"},
                        {"stage": "smoke_test", "status": "success", "duration": 60, "message": "Smoke tests passed"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10002"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=1, hours=10),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_003",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4",
                "branch": "feature/auth",
                "environment": "dev",
                "status": "failed",
                "workflow_run_id": 10003,
                "started_at": base_time + timedelta(days=2, hours=14),
                "completed_at": base_time + timedelta(days=2, hours=14, minutes=8),
                "triggered_by": "demo",
                "rollback_available": False,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 30, "message": "Checked out commit c3d4e5f"},
                        {"stage": "build", "status": "success", "duration": 250, "message": "Docker image built: demo/app:feature-auth"},
                        {"stage": "test", "status": "failed", "duration": 120, "message": "Test failed: test_user_login - AssertionError: Expected 200, got 401"},
                        {"stage": "deploy", "status": "skipped", "duration": 0, "message": "Deployment skipped due to test failure"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10003",
                    "error": "Test failure in test_user_login"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=2, hours=14),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_004",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5",
                "branch": "main",
                "environment": "prod",
                "status": "success",
                "workflow_run_id": 10004,
                "started_at": base_time + timedelta(days=3, hours=9),
                "completed_at": base_time + timedelta(days=3, hours=9, minutes=30),
                "triggered_by": "demo",
                "rollback_available": True,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 20, "message": "Checked out commit d4e5f6a"},
                        {"stage": "build", "status": "success", "duration": 400, "message": "Docker image built: demo/app:v1.1.0"},
                        {"stage": "test", "status": "success", "duration": 250, "message": "All tests passed (52 tests)"},
                        {"stage": "security_scan", "status": "success", "duration": 180, "message": "No vulnerabilities found"},
                        {"stage": "deploy", "status": "success", "duration": 300, "message": "Blue-green deploy to prod complete"},
                        {"stage": "health_check", "status": "success", "duration": 120, "message": "All health checks passing"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10004"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=3, hours=9),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_005",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6",
                "branch": "hotfix/memory-leak",
                "environment": "staging",
                "status": "failed",
                "workflow_run_id": 10005,
                "started_at": base_time + timedelta(days=4, hours=16),
                "completed_at": base_time + timedelta(days=4, hours=16, minutes=5),
                "triggered_by": "demo",
                "rollback_available": False,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 25, "message": "Checked out commit e5f6a1b"},
                        {"stage": "build", "status": "success", "duration": 350, "message": "Docker image built: demo/app:hotfix-memory"},
                        {"stage": "test", "status": "success", "duration": 200, "message": "All tests passed (50 tests)"},
                        {"stage": "deploy", "status": "failed", "duration": 90, "message": "Kubernetes deployment timeout: pod stuck in Pending"},
                        {"stage": "rollback", "status": "success", "duration": 60, "message": "Rolled back to previous revision"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10005",
                    "error": "Kubernetes timeout - insufficient cluster resources"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=4, hours=16),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_006",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b",
                "branch": "main",
                "environment": "dev",
                "status": "success",
                "workflow_run_id": 10006,
                "started_at": base_time + timedelta(days=5, hours=11),
                "completed_at": base_time + timedelta(days=5, hours=11, minutes=12),
                "triggered_by": "demo",
                "rollback_available": True,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 20, "message": "Checked out commit f6a1b2c"},
                        {"stage": "build", "status": "success", "duration": 300, "message": "Docker image built: demo/app:v1.1.1"},
                        {"stage": "test", "status": "success", "duration": 150, "message": "All tests passed (51 tests)"},
                        {"stage": "deploy", "status": "success", "duration": 90, "message": "Deployed to dev namespace"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10006"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=5, hours=11),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_007",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c",
                "branch": "main",
                "environment": "staging",
                "status": "success",
                "workflow_run_id": 10007,
                "started_at": base_time + timedelta(days=6, hours=8),
                "completed_at": base_time + timedelta(days=6, hours=8, minutes=18),
                "triggered_by": "demo",
                "rollback_available": True,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 15, "message": "Checked out commit a1b2c3d"},
                        {"stage": "build", "status": "success", "duration": 420, "message": "Docker image built: demo/app:v1.1.2"},
                        {"stage": "test", "status": "success", "duration": 180, "message": "All tests passed (53 tests)"},
                        {"stage": "deploy", "status": "success", "duration": 120, "message": "Deployed to staging namespace"},
                        {"stage": "integration_test", "status": "success", "duration": 180, "message": "Integration tests passed"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10007"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=6, hours=8),
            },
            {
                "project_id": project.id,
                "deployment_id": "dep_demo_008",
                "repository": project.repository_url or "github.com/demo/repo",
                "commit_sha": "b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d",
                "branch": "main",
                "environment": "prod",
                "status": "success",
                "workflow_run_id": 10008,
                "started_at": base_time + timedelta(days=7, hours=10),
                "completed_at": base_time + timedelta(days=7, hours=10, minutes=25),
                "triggered_by": "demo",
                "rollback_available": True,
                "logs_json": json.dumps({
                    "stages": [
                        {"stage": "checkout", "status": "success", "duration": 20, "message": "Checked out commit b2c3d4e"},
                        {"stage": "build", "status": "success", "duration": 380, "message": "Docker image built: demo/app:v1.2.0"},
                        {"stage": "test", "status": "success", "duration": 220, "message": "All tests passed (55 tests)"},
                        {"stage": "security_scan", "status": "success", "duration": 160, "message": "No vulnerabilities found"},
                        {"stage": "deploy", "status": "success", "duration": 280, "message": "Canary deploy to prod (10% -> 100%)"},
                        {"stage": "health_check", "status": "success", "duration": 120, "message": "All health checks passing, latency p95=45ms"},
                    ],
                    "build_url": "https://github.com/demo/repo/actions/runs/10008"
                }),
                "deployed_by": "demo",
                "created_at": base_time + timedelta(days=7, hours=10),
            },
        ]

        for dep_data in demo_deployments:
            existing = Deployment.query.filter_by(deployment_id=dep_data["deployment_id"]).first()
            if not existing:
                dep = Deployment(**dep_data)
                db.session.add(dep)
        
        db.session.commit()
        print(f"Created {len(demo_deployments)} demo deployments")


def create_demo_incidents(app):
    """Create incidents for failed deployments."""
    with app.app_context():
        failed_deployments = Deployment.query.filter_by(status="failed").all()
        
        for dep in failed_deployments:
            existing = Incident.query.filter_by(project_id=dep.project_id).first()
            if not existing:
                if "test" in dep.logs_json.lower():
                    category = "deployment"
                    root_cause = "Test failure in test_user_login - authentication logic regression"
                else:
                    category = "infrastructure"
                    root_cause = "Kubernetes timeout - insufficient cluster resources for staging namespace"
                
                inc = Incident(
                    incident_id=f"INC-{dep.deployment_id}",
                    summary=f"Deployment {dep.deployment_id} failed in {dep.environment}",
                    severity="high" if dep.environment == "prod" else "medium",
                    category=category,
                    repository=dep.repository,
                    project_id=dep.project_id,
                    status="resolved",
                    root_cause=root_cause,
                    source="demo",
                    created_at=dep.completed_at or dep.created_at,
                    resolved_at=dep.completed_at + timedelta(hours=2) if dep.completed_at else None,
                )
                db.session.add(inc)
        
        db.session.commit()
        print(f"Created incidents for failed deployments")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="Allow seeding non-local databases")
    args = ap.parse_args()
    
    url = os.getenv("DATABASE_URL", "sqlite:///../backend/database/app.db")
    print(f"Target database: {mask_db_url(url)}")
    
    # Check if it's a local DB
    is_local = any(x in url for x in ["sqlite", "localhost", "127.0.0.1"])
    if not is_local and not args.force:
        print("Refusing: non-local DB detected. Use --force to override.")
        print("  Example: DATABASE_URL=postgresql://... python scripts/seed_demo.py --force")
        sys.exit(1)
    
    app = create_app(testing=False)
    with app.app_context():
        db.create_all()
        
        # Create demo user
        if not User.query.filter_by(username="demo").first():
            u = User(username="demo", email="demo@example.com", name="Demo", role="developer")
            u.set_password("DemoPass123!")
            db.session.add(u)
        
        # Create demo project
        if not Project.query.filter_by(name="Demo Project").first():
            db.session.add(Project(name="Demo Project", repository_url="https://github.com/demo/repo"))
        
        db.session.commit()
        
        create_demo_deployments(app)
        create_demo_incidents(app)
        
        print("Demo data seeded successfully!")


if __name__ == "__main__":
    main()

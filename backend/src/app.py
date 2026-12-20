import os
from dotenv import load_dotenv

dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
load_dotenv(dotenv_path)

import uuid
from flask import Flask, g, request
from flask_cors import CORS
from config.config import Config, validate_environment
from extensions import db, migrate, jwt
from routes.auth import auth_bp, limiter as auth_limiter
from routes.projects import projects_bp
from routes.deployments import deployments_bp
from routes.clusters import clusters_bp
from routes.incidents import incidents_bp
from routes.github import github_bp
from routes.docker import docker_bp
from routes.kubernetes import kubernetes_bp
from routes.orchestration import orchestration_bp
from routes.metrics import metrics_bp
from routes.prometheus import prometheus_bp
from routes.grafana import grafana_bp
from routes.alertmanager import alertmanager_bp
from routes.pipelines import pipelines_bp
from routes.analytics import analytics_bp
from routes.diagnostics import diagnostics_bp
from routes.repository_health import repository_health_bp
from routes.health import register_health_routes
from routes.github_workflows import github_workflows_bp
from routes.deployment_providers import deployment_providers_bp
from utils.logging import setup_logging
from utils.metrics import register_metrics
from orchestration.collectors.github_collector import GitHubEvidenceCollector
from orchestration.collectors.docker_collector import DockerEvidenceCollector
from orchestration.collectors.kubernetes_collector import KubernetesEvidenceCollector
from orchestration.collectors.prometheus_collector import PrometheusEvidenceCollector
from orchestration.collectors.grafana_collector import GrafanaEvidenceCollector

logger = setup_logging()


def _init_orchestration(app):
    try:
        from routes.orchestration import _service as os_service

        os_service.collector_registry.register("github", GitHubEvidenceCollector())
        os_service.collector_registry.register("docker", DockerEvidenceCollector())
        os_service.collector_registry.register(
            "kubernetes", KubernetesEvidenceCollector()
        )
        os_service.collector_registry.register(
            "prometheus", PrometheusEvidenceCollector()
        )
        os_service.collector_registry.register("grafana", GrafanaEvidenceCollector())

        from orchestration.notifications.manager import register_default_providers
        register_default_providers(os_service.notification_service)

        logger.info(
            f"Orchestration engine initialized with "
            f"{len(os_service.collector_registry.list_collectors())} collectors and "
            f"{len(os_service.notification_service.list_providers())} notification providers"
        )
    except Exception as e:
        logger.warning(f"Orchestration init skipped: {e}")


def _enforce_strict_jwt_secret(testing=False):
    """Refuse to boot in production with the insecure default JWT secret."""
    default_secret = "devflow-super-secret-key-change-in-prod"
    env = os.getenv("FLASK_ENV", "").lower()
    debug = os.getenv("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
    dev_mode = env in ("development", "dev") or debug
    if testing or dev_mode:
        return
    if Config.JWT_SECRET_KEY in (None, "", default_secret):
        raise RuntimeError(
            "JWT_SECRET_KEY is unset or still the insecure default. "
            "Set a unique JWT_SECRET_KEY before running in production."
        )


def create_app(testing=False):
    validate_environment()
    app = Flask(__name__)
    if testing:
        app.config['TESTING'] = True

    app.config['SQLALCHEMY_DATABASE_URI'] = Config.SQLALCHEMY_DATABASE_URI
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = Config.SQLALCHEMY_TRACK_MODIFICATIONS
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = Config.SQLALCHEMY_ENGINE_OPTIONS
    app.config['JWT_SECRET_KEY'] = Config.JWT_SECRET_KEY
    _enforce_strict_jwt_secret(testing)
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = Config.JWT_ACCESS_TOKEN_EXPIRES
    app.config['AI_PROVIDER'] = Config.AI_PROVIDER
    app.config['OPENAI_API_KEY'] = Config.OPENAI_API_KEY
    app.config['OPENAI_API_BASE'] = Config.OPENAI_API_BASE
    app.config['OPENAI_MODEL'] = Config.OPENAI_MODEL
    app.config['OLLAMA_URL'] = Config.OLLAMA_URL
    app.config['OLLAMA_MODEL'] = Config.OLLAMA_MODEL
    app.config['GROQ_API_KEY'] = Config.GROQ_API_KEY
    app.config['GROQ_MODEL'] = Config.GROQ_MODEL
    app.config['AI_TIMEOUT'] = Config.AI_TIMEOUT
    app.config['AI_MAX_CONCURRENT_REQUESTS'] = Config.AI_MAX_CONCURRENT_REQUESTS
    app.config['AI_RATE_LIMIT_BACKOFF'] = Config.AI_RATE_LIMIT_BACKOFF
    app.config['AI_ANALYSIS_CACHE'] = Config.AI_ANALYSIS_CACHE
    app.config['TOKEN_ENCRYPTION_KEY'] = Config.TOKEN_ENCRYPTION_KEY

    frontend_url = Config.FRONTEND_URL
    if frontend_url:
        CORS(app, resources={r"/api/*": {"origins": frontend_url}}, supports_credentials=True)
        logger.info("CORS restricted to frontend URL: %s", frontend_url)
    else:
        CORS(app)
        logger.info("CORS: no FRONTEND_URL set — allowing all origins (dev mode)")

    auth_limiter.init_app(app)
    logger.info("Rate limiter initialized (10/min login, 5/min register)")

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    register_metrics(app)

    @app.before_request
    def set_request_id():
        from utils.logging import set_request_id
        rid = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
        set_request_id(rid)
        g.request_id = rid

    @app.after_request
    def add_request_id(response):
        if hasattr(g, "request_id"):
            response.headers["X-Request-ID"] = g.request_id
        return response

    app.register_blueprint(auth_bp, url_prefix='/api/v1/auth')
    app.register_blueprint(projects_bp, url_prefix='/api/v1/projects')
    app.register_blueprint(deployments_bp, url_prefix='/api/v1/deployments')
    app.register_blueprint(clusters_bp, url_prefix='/api/v1/clusters')
    app.register_blueprint(incidents_bp, url_prefix='/api/v1/incidents')
    app.register_blueprint(github_bp, url_prefix='/api/v1/github')
    app.register_blueprint(orchestration_bp, url_prefix='/api/v1/orchestration')
    app.register_blueprint(docker_bp, url_prefix='/api/v1/docker')
    app.register_blueprint(kubernetes_bp, url_prefix='/api/v1/kubernetes')
    app.register_blueprint(metrics_bp, url_prefix='/api/v1/metrics')
    app.register_blueprint(prometheus_bp, url_prefix='/api/v1/prometheus')
    app.register_blueprint(grafana_bp, url_prefix='/api/v1/grafana')
    app.register_blueprint(alertmanager_bp, url_prefix='/api/v1/alertmanager')
    app.register_blueprint(pipelines_bp, url_prefix='/api/v1/pipelines')
    app.register_blueprint(analytics_bp, url_prefix='/api/v1/analytics')
    app.register_blueprint(diagnostics_bp, url_prefix='/api/v1/diagnostics')
    app.register_blueprint(repository_health_bp, url_prefix='/api/v1')
    app.register_blueprint(github_workflows_bp, url_prefix='/api/v1/github/workflows')
    app.register_blueprint(deployment_providers_bp, url_prefix='/api/v1/deployments/providers')

    _init_orchestration(app)

    register_health_routes(app)

    if app.config.get('TESTING'):
        logger.info("Testing mode — skipping slow external service initialization")

    @app.teardown_appcontext
    def shutdown_session(exception=None):
        db.session.remove()

    with app.app_context():
        if not os.environ.get("SKIP_STARTUP_SCHEMA_INIT"):
            try:
                logger.info("Checking database schema...")
                db.create_all()
                db.session.commit()
                logger.info("Database schema ready")
            except Exception as e:
                db.session.rollback()
                logger.warning("Database schema initialization failed: %s", e)

        try:
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            if "incident" in inspector.get_table_names():
                cols = [c["name"] for c in inspector.get_columns("incident")]
                if "resolution_reason" not in cols:
                    db.session.execute(
                        db.text("ALTER TABLE incident ADD COLUMN resolution_reason VARCHAR(255) DEFAULT ''")
                    )
                    db.session.commit()
                    logger.info("Applied missing column: incident.resolution_reason")
                if "analysis_json" not in cols:
                    db.session.execute(
                        db.text("ALTER TABLE incident ADD COLUMN analysis_json TEXT DEFAULT '{}'")
                    )
                    db.session.commit()
                    logger.info("Applied missing column: incident.analysis_json")
                if "ai_analysis_id" not in cols:
                    db.session.execute(
                        db.text("ALTER TABLE incident ADD COLUMN ai_analysis_id INTEGER")
                    )
                    db.session.commit()
                    logger.info("Applied missing column: incident.ai_analysis_id")
            if "deployment" in inspector.get_table_names():
                cols = [c["name"] for c in inspector.get_columns("deployment")]
                for col, coltype in [
                    ("deployment_id", "VARCHAR(36)"),
                    ("repository", "VARCHAR(255) DEFAULT ''"),
                    ("commit_sha", "VARCHAR(40) DEFAULT ''"),
                    ("branch", "VARCHAR(100) DEFAULT ''"),
                    ("workflow_run_id", "INTEGER"),
                    ("started_at", "TIMESTAMP WITH TIME ZONE"),
                    ("completed_at", "TIMESTAMP WITH TIME ZONE"),
                    ("triggered_by", "VARCHAR(50) DEFAULT ''"),
                    ("rollback_available", "BOOLEAN DEFAULT FALSE"),
                    ("logs_json", "TEXT DEFAULT '{}'"),
                ]:
                    if col not in cols:
                        db.session.execute(
                            db.text(f"ALTER TABLE deployment ADD COLUMN {col} {coltype}")
                        )
                        logger.info("Applied missing column: deployment.%s", col)
                db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.debug("Schema migration skipped: %s", e)

        try:
            from models import User
            if User.query.count() == 0:
                admin_username = os.getenv("ADMIN_USERNAME", "")
                admin_email = os.getenv("ADMIN_EMAIL", "")
                admin_password = os.getenv("ADMIN_PASSWORD", "")
                if admin_username and admin_email and admin_password:
                    admin = User(
                        name="Admin",
                        email=admin_email,
                        username=admin_username,
                        role="admin"
                    )
                    admin.set_password(admin_password)
                    db.session.add(admin)
                    db.session.commit()
                    logger.info("Initial admin user created")
        except Exception as e:
            db.session.rollback()
            logger.warning("Admin bootstrap skipped: %s", e)

        if not app.config.get('TESTING'):
            try:
                from orchestration.ai.service import AIService
                ai = AIService()
                provider = ai._get_provider()
                if provider:
                    logger.info("AI service initialized: provider=%s model=%s", provider.name(), provider.model_name())
                else:
                    logger.warning("AI service initialized but no provider configured")
            except Exception as e:
                logger.warning("AI service init skipped: %s", e)

    if not app.config.get('TESTING'):
        try:
            from orchestration.detectors.prometheus_detector import PrometheusIncidentDetector
            detector = PrometheusIncidentDetector(interval=30)
            detector.start(app)
            app._prometheus_detector = detector
            logger.info("Prometheus incident detector started")
        except Exception as e:
            logger.warning("Prometheus incident detector init skipped: %s", e)

        # Deployment reconciliation background job
        try:
            import threading
            import time
            from services.deployment_service import DeploymentService
            from models import User

            def deployment_reconciliation_worker():
                """Background worker to reconcile stale deployments every 60 seconds."""
                with app.app_context():
                    while True:
                        try:
                            time.sleep(60)
                            # Get system user for reconciliation
                            user = User.query.filter_by(username="system").first()
                            if user:
                                DeploymentService.reconcile_stale_deployments(user)
                                logger.debug("Deployment reconciliation completed")
                            else:
                                logger.debug("No system user found, skipping deployment reconciliation")
                        except Exception as e:
                            logger.warning("Deployment reconciliation error: %s", e)

            reconciliation_thread = threading.Thread(target=deployment_reconciliation_worker, daemon=True)
            reconciliation_thread.start()
            logger.info("Deployment reconciliation background job started (60s interval)")
        except Exception as e:
            logger.warning("Deployment reconciliation background job init skipped: %s", e)

        # GitHub workflow sync background job
        try:
            import threading
            import time
            from services.github_workflow_sync import get_github_workflow_sync_service
            from models import User

            def github_workflow_sync_worker():
                """Background worker to sync GitHub workflow runs every 5 minutes."""
                with app.app_context():
                    while True:
                        try:
                            time.sleep(300)  # 5 minutes
                            # Collect usernames as primitives so no detached ORM
                            # objects are held across sync_user_workflows (which
                            # resets the session). The service re-queries by username.
                            usernames = [u.username for u in User.query.filter(User.github_token != "").all()]
                            for username in usernames:
                                try:
                                    service = get_github_workflow_sync_service()
                                    result = service.sync_user_workflows(username, per_repo=20, since_days=1)
                                    if result.get("synced", 0) > 0:
                                        logger.info(f"GitHub workflow sync for {username}: {result['synced']} runs synced")
                                except Exception as e:
                                    logger.warning(f"GitHub workflow sync for {username} failed: {e}")
                            # Clean up any stale sessions
                            try:
                                db.session.remove()
                            except Exception:
                                pass
                        except Exception as e:
                            logger.warning("GitHub workflow sync worker error: %s", e)

            sync_thread = threading.Thread(target=github_workflow_sync_worker, daemon=True)
            sync_thread.start()
            logger.info("GitHub workflow sync background job started (5 min interval)")
        except Exception as e:
            logger.warning("GitHub workflow sync background job init skipped: %s", e)

        # Deployment provider sync background job (Render/Vercel)
        try:
            import threading
            import time
            from services.deployment_provider_sync import get_deployment_provider_sync_service
            from models import User

            def deployment_provider_sync_worker():
                """Background worker to sync Render/Vercel deployments every 5 minutes."""
                with app.app_context():
                    while True:
                        try:
                            time.sleep(300)  # 5 minutes
                            # Sync for all users
                            users = User.query.all()
                            for user in users:
                                try:
                                    service = get_deployment_provider_sync_service()
                                    result = service.sync_user_deployments(user.username, provider="all", limit=20)
                                    if result.get("synced", 0) > 0:
                                        logger.info(f"Deployment provider sync for {user.username}: {result['synced']} deployments synced")
                                except Exception as e:
                                    logger.warning(f"Deployment provider sync for {user.username} failed: {e}")
                            # Clean up any stale sessions
                            try:
                                db.session.remove()
                            except Exception:
                                pass
                        except Exception as e:
                            logger.warning("Deployment provider sync worker error: %s", e)

            provider_sync_thread = threading.Thread(target=deployment_provider_sync_worker, daemon=True)
            provider_sync_thread.start()
            logger.info("Deployment provider sync background job started (5 min interval)")
        except Exception as e:
            logger.warning("Deployment provider sync background job init skipped: %s", e)

    logger.info(f"{Config.APP_NAME} v{Config.APP_VERSION} started")
    return app

if __name__ == "__main__":
    import signal
    import sys
    from services.metrics_service import start_metrics_sampler
    from services.remote_write_service import start_remote_write, stop_remote_write
    from utils.metrics import start_heartbeat, stop_heartbeat

    app = create_app()

    # Start monitoring services for development mode (outside Gunicorn).
    start_heartbeat()
    start_metrics_sampler()
    start_remote_write()

    def _handle_shutdown(signum, frame):
        logger.info("Received signal %s; stopping metrics services", signum)
        stop_remote_write()
        stop_heartbeat()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)

    app.run(
        host="0.0.0.0",
        port=Config.PORT,
        debug=Config.FLASK_DEBUG,
    )


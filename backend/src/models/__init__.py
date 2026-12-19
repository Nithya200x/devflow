import uuid

from extensions import db
from werkzeug.security import generate_password_hash, check_password_hash
from utils.time import now

class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, default="")
    email = db.Column(db.String(120), unique=True, nullable=False, default="")
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="developer")
    github_token = db.Column(db.Text, default="")
    github_username = db.Column(db.String(80), default="")
    created_at = db.Column(db.DateTime(timezone=True), default=now)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'username': self.username,
            'role': self.role,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Project(db.Model):
    __tablename__ = 'project'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    repository_url = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime(timezone=True), default=now)

class Cluster(db.Model):
    __tablename__ = 'cluster'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    status = db.Column(db.String(50), default="active")
    node_count = db.Column(db.Integer, default=3)
    created_at = db.Column(db.DateTime(timezone=True), default=now)

class Deployment(db.Model):
    __tablename__ = 'deployment'
    id = db.Column(db.Integer, primary_key=True)
    deployment_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: uuid.uuid4().hex[:12])
    project_id = db.Column(db.Integer, db.ForeignKey('connected_project.id'), nullable=False)
    repository = db.Column(db.String(255), default="")
    commit_sha = db.Column(db.String(40), default="")
    branch = db.Column(db.String(100), default="")
    environment = db.Column(db.String(20), default="dev")
    status = db.Column(db.String(20), default="queued")
    workflow_run_id = db.Column(db.Integer, nullable=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    triggered_by = db.Column(db.String(50), default="")
    rollback_available = db.Column(db.Boolean, default=False)
    logs_json = db.Column(db.Text, default="{}")
    deployed_by = db.Column(db.String(50))
    created_at = db.Column(db.DateTime(timezone=True), default=now)

class Incident(db.Model):
    __tablename__ = 'incident'
    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(db.String(50), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(50), default="open")
    severity = db.Column(db.String(20), default="medium")
    source = db.Column(db.String(100), default="")
    project_id = db.Column(db.Integer, db.ForeignKey('connected_project.id'), nullable=True)
    evidence_json = db.Column(db.Text, default="[]")
    timeline_json = db.Column(db.Text, default="[]")
    ai_analysis_id = db.Column(db.Integer, db.ForeignKey('ai_analysis.id'), nullable=True)
    analysis_json = db.Column(db.Text, default="{}")
    created_at = db.Column(db.DateTime(timezone=True), default=now)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolution_reason = db.Column(db.String(255), default="")


class DetectorConfig(db.Model):
    __tablename__ = 'detector_config'
    id = db.Column(db.Integer, primary_key=True)
    trigger_key = db.Column(db.String(100), unique=True, nullable=False)
    enabled = db.Column(db.Boolean, default=True)
    promql = db.Column(db.Text, nullable=False)
    severity = db.Column(db.String(20), default="warning")
    title_template = db.Column(db.String(255), default="")
    description_template = db.Column(db.Text, default="")
    threshold = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=now)
    updated_at = db.Column(db.DateTime(timezone=True), default=now, onupdate=now)


class ConnectedProject(db.Model):
    __tablename__ = 'connected_project'
    id = db.Column(db.Integer, primary_key=True)
    # GitHub repo info
    name = db.Column(db.String(100), nullable=False)
    github_owner = db.Column(db.String(100), nullable=False)
    github_repo = db.Column(db.String(100), nullable=False)
    github_repo_id = db.Column(db.BigInteger, nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    html_url = db.Column(db.String(255), default="")
    clone_url = db.Column(db.String(255), default="")
    default_branch = db.Column(db.String(50), default="main")
    visibility = db.Column(db.String(20), default="public")
    language = db.Column(db.String(50), default="")
    stars = db.Column(db.Integer, default=0)
    forks = db.Column(db.Integer, default=0)
    topics = db.Column(db.Text, default="")
    # DevOps mapping fields
    docker_container = db.Column(db.String(100), default="")
    docker_image = db.Column(db.String(200), default="")
    kubernetes_namespace = db.Column(db.String(100), default="")
    kubernetes_deployment = db.Column(db.String(100), default="")
    prometheus_labels = db.Column(db.Text, default="")
    grafana_dashboard = db.Column(db.String(200), default="")
    # Status
    status = db.Column(db.String(20), default="active")
    connected_by = db.Column(db.String(80), db.ForeignKey('user.username'), nullable=False)
    connected_at = db.Column(db.DateTime(timezone=True), default=now)


class GitRepository(db.Model):
    __tablename__ = 'git_repository'
    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.BigInteger, nullable=False)
    owner = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    html_url = db.Column(db.String(255), nullable=False)
    clone_url = db.Column(db.String(255), default="")
    default_branch = db.Column(db.String(50), default="main")
    visibility = db.Column(db.String(20), default="public")
    language = db.Column(db.String(50), default="")
    stars = db.Column(db.Integer, default=0)
    forks = db.Column(db.Integer, default=0)
    topics = db.Column(db.Text, default="")
    webhook_enabled = db.Column(db.Boolean, default=False)
    connected_by = db.Column(db.String(80), db.ForeignKey('user.username'), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=now)


class NotificationProviderConfig(db.Model):
    __tablename__ = 'notification_provider_config'
    id = db.Column(db.Integer, primary_key=True)
    provider_name = db.Column(db.String(50), unique=True, nullable=False)
    enabled = db.Column(db.Boolean, default=False)
    min_severity = db.Column(db.String(20), default="medium")
    config_json = db.Column(db.Text, default="{}")
    updated_at = db.Column(db.DateTime(timezone=True), default=now, onupdate=now)


class NotificationDeliveryLog(db.Model):
    __tablename__ = 'notification_delivery_log'
    id = db.Column(db.Integer, primary_key=True)
    provider_name = db.Column(db.String(50), nullable=False, index=True)
    event_type = db.Column(db.String(50), nullable=False)
    incident_id = db.Column(db.String(50), nullable=True, index=True)
    severity = db.Column(db.String(20), default="")
    recipient = db.Column(db.String(255), default="")
    status = db.Column(db.String(20), nullable=False, default="sent")
    error_message = db.Column(db.Text, default="")
    payload_summary = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime(timezone=True), default=now)


class GitHubWorkflowRun(db.Model):
    __tablename__ = 'github_workflow_run'
    id = db.Column(db.Integer, primary_key=True)
    # GitHub workflow run identifiers
    run_id = db.Column(db.BigInteger, nullable=False, index=True)  # GitHub's run ID
    run_number = db.Column(db.Integer, nullable=False)  # GitHub's run number
    run_attempt = db.Column(db.Integer, default=1)
    # Repository info
    repo_owner = db.Column(db.String(100), nullable=False, index=True)
    repo_name = db.Column(db.String(100), nullable=False, index=True)
    repo_full_name = db.Column(db.String(200), nullable=False)
    # Workflow info
    workflow_name = db.Column(db.String(255), nullable=False)
    workflow_id = db.Column(db.BigInteger, nullable=False)
    # Commit info
    commit_sha = db.Column(db.String(40), nullable=False)
    commit_message = db.Column(db.Text, default="")
    branch = db.Column(db.String(100), nullable=False)
    # Status
    status = db.Column(db.String(20), nullable=False)  # queued, in_progress, completed
    conclusion = db.Column(db.String(20), nullable=True)  # success, failure, cancelled, skipped, timed_out, action_required
    # Actor
    actor_login = db.Column(db.String(100), nullable=False)
    actor_avatar_url = db.Column(db.String(255), default="")
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False)
    run_started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    # URLs
    html_url = db.Column(db.String(255), default="")
    jobs_url = db.Column(db.String(255), default="")
    logs_url = db.Column(db.String(255), default="")
    # Provider tracking
    provider = db.Column(db.String(20), default="github_actions")  # github_actions, render, vercel, kubernetes, simulated
    # Sync metadata
    synced_at = db.Column(db.DateTime(timezone=True), default=now)
    synced_by = db.Column(db.String(80), db.ForeignKey('user.username'), nullable=False)
    
    __table_args__ = (
        db.UniqueConstraint('run_id', 'repo_owner', 'repo_name', name='uq_github_workflow_run'),
    )


class RenderDeployment(db.Model):
    __tablename__ = 'render_deployment'
    id = db.Column(db.Integer, primary_key=True)
    # Render deployment identifiers
    deploy_id = db.Column(db.String(100), nullable=False, index=True)  # Render's deploy ID
    service_id = db.Column(db.String(100), nullable=False)
    # Commit info
    commit_sha = db.Column(db.String(40), nullable=False)
    commit_message = db.Column(db.Text, default="")
    branch = db.Column(db.String(100), nullable=False)
    # Status
    status = db.Column(db.String(20), nullable=False)  # created, build_in_progress, update_in_progress, live, failed, canceled
    # Actor
    created_by = db.Column(db.String(100), default="")
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)
    # URLs
    deploy_url = db.Column(db.String(255), default="")
    dashboard_url = db.Column(db.String(255), default="")
    # Provider tracking
    provider = db.Column(db.String(20), default="render")
    # Sync metadata
    synced_at = db.Column(db.DateTime(timezone=True), default=now)
    synced_by = db.Column(db.String(80), db.ForeignKey('user.username'), nullable=False)
    
    __table_args__ = (
        db.UniqueConstraint('deploy_id', 'service_id', name='uq_render_deployment'),
    )


class VercelDeployment(db.Model):
    __tablename__ = 'vercel_deployment'
    id = db.Column(db.Integer, primary_key=True)
    # Vercel deployment identifiers
    deployment_id = db.Column(db.String(100), nullable=False, index=True)  # Vercel's deployment ID
    project_id = db.Column(db.String(100), nullable=False)
    # Commit info
    commit_sha = db.Column(db.String(40), nullable=False)
    commit_message = db.Column(db.Text, default="")
    branch = db.Column(db.String(100), nullable=False)
    # Status
    status = db.Column(db.String(20), nullable=False)  # queued, building, ready, error, canceled
    # Actor
    creator = db.Column(db.String(100), default="")
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False)
    ready_at = db.Column(db.DateTime(timezone=True), nullable=True)
    # URLs
    url = db.Column(db.String(255), default="")
    inspector_url = db.Column(db.String(255), default="")
    # Provider tracking
    provider = db.Column(db.String(20), default="vercel")
    # Sync metadata
    synced_at = db.Column(db.DateTime(timezone=True), default=now)
    synced_by = db.Column(db.String(80), db.ForeignKey('user.username'), nullable=False)
    
    __table_args__ = (
        db.UniqueConstraint('deployment_id', 'project_id', name='uq_vercel_deployment'),
    )

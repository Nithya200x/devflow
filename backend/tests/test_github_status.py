import os
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['TOKEN_ENCRYPTION_KEY'] = 'test-encryption-key-32-bytes-long!!'
os.environ['TOKEN_ENCRYPTION_SALT'] = 'test-salt'

import pytest
from unittest.mock import patch, MagicMock
from app import create_app
from extensions import db as _db
from services.github_status import (
    get_github_token_for_user,
    check_github_status,
    get_github_service,
    GitHubStatus,
)


@pytest.fixture
def app():
    application = create_app(testing=True)
    application.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    application.config['TOKEN_ENCRYPTION_KEY'] = 'test-encryption-key-32-bytes-long!!'
    with application.app_context():
        _db.create_all()
        yield application
        _db.drop_all()


class TestGetGitHubTokenForUser:
    """Tests for get_github_token_for_user function."""

    def test_user_pat_priority_over_env(self, app):
        """User's stored PAT should be used first, before env GITHUB_TOKEN."""
        with app.app_context():
            from models import User
            from extensions import db
            from utils.encryption import encrypt_token

            # Create user with PAT
            user = User(username="testuser", email="test@example.com", name="Test User")
            user.set_password("password123")
            user.github_token = encrypt_token("user-pat-token")
            user.github_username = "testuser"
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {"GITHUB_TOKEN": "env-token"}):
                from config.config import Config
                Config.GITHUB_TOKEN = "env-token"
                
                token, source = get_github_token_for_user("testuser")
                assert token == "user-pat-token"
                assert source == "user_pat"

    def test_env_token_when_no_user_pat(self, app):
        """Env GITHUB_TOKEN should be used when user has no PAT."""
        with app.app_context():
            from models import User
            from extensions import db

            # Create user without PAT
            user = User(username="testuser2", email="test2@example.com", name="Test User 2")
            user.set_password("password123")
            user.github_token = ""
            user.github_username = ""
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {"GITHUB_TOKEN": "env-token"}):
                from config.config import Config
                Config.GITHUB_TOKEN = "env-token"
                
                token, source = get_github_token_for_user("testuser2")
                assert token == "env-token"
                assert source == "env_token"

    def test_neither_when_no_token(self, app):
        """Should return (None, None) when neither user PAT nor env token exists."""
        with app.app_context():
            from models import User
            from extensions import db

            # Create user without PAT
            user = User(username="testuser3", email="test3@example.com", name="Test User 3")
            user.set_password("password123")
            user.github_token = ""
            user.github_username = ""
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                token, source = get_github_token_for_user("testuser3")
                assert token is None
                assert source is None


class TestCheckGitHubStatus:
    """Tests for check_github_status function."""

    def test_not_configured_when_no_token(self, app):
        """Should return not_configured when no token available."""
        with app.app_context():
            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                result = check_github_status("nonexistent_user")
                assert result["status"] == GitHubStatus.NOT_CONFIGURED
                assert result["connected"] is False
                assert "not configured" in result["detail"].lower()
                assert result["source"] is None

    def test_healthy_with_user_pat(self, app):
        """Should return healthy when user PAT works."""
        with app.app_context():
            from models import User
            from extensions import db
            from utils.encryption import encrypt_token

            user = User(username="testuser4", email="test4@example.com", name="Test User 4")
            user.set_password("password123")
            user.github_token = encrypt_token("valid-user-pat")
            user.github_username = "testuser4"
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service.get_user.return_value = {"login": "testuser4", "id": 123}
                    mock_service_class.return_value = mock_service
                    
                    result = check_github_status("testuser4")
                    assert result["status"] == GitHubStatus.HEALTHY
                    assert result["connected"] is True
                    assert "testuser4" in result["detail"]
                    assert result["source"] == "user_pat"
                    assert result["github_username"] == "testuser4"

    def test_healthy_with_env_token(self, app):
        """Should return healthy when env token works."""
        with app.app_context():
            from models import User
            from extensions import db

            user = User(username="testuser5", email="test5@example.com", name="Test User 5")
            user.set_password("password123")
            user.github_token = ""
            user.github_username = ""
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {"GITHUB_TOKEN": "valid-env-token"}):
                from config.config import Config
                Config.GITHUB_TOKEN = "valid-env-token"
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service.get_user.return_value = {"login": "envuser", "id": 456}
                    mock_service_class.return_value = mock_service
                    
                    result = check_github_status("testuser5")
                    assert result["status"] == GitHubStatus.HEALTHY
                    assert result["connected"] is True
                    assert "envuser" in result["detail"]
                    assert result["source"] == "env_token"
                    assert result["github_username"] == "envuser"

    def test_authentication_failed_on_401(self, app):
        """Should return authentication_failed on 401 error."""
        with app.app_context():
            from models import User
            from extensions import db
            from utils.encryption import encrypt_token

            user = User(username="testuser6", email="test6@example.com", name="Test User 6")
            user.set_password("password123")
            user.github_token = encrypt_token("invalid-pat")
            user.github_username = "testuser6"
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service.get_user.side_effect = PermissionError("401 Unauthorized")
                    mock_service_class.return_value = mock_service
                    
                    result = check_github_status("testuser6")
                    assert result["status"] == GitHubStatus.AUTHENTICATION_FAILED
                    assert result["connected"] is False
                    assert "invalid" in result["detail"].lower() or "expired" in result["detail"].lower()

    def test_rate_limited_on_403(self, app):
        """Should return rate_limited on 403 error."""
        with app.app_context():
            from models import User
            from extensions import db
            from utils.encryption import encrypt_token

            user = User(username="testuser7", email="test7@example.com", name="Test User 7")
            user.set_password("password123")
            user.github_token = encrypt_token("rate-limited-pat")
            user.github_username = "testuser7"
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service.get_user.side_effect = PermissionError("403 Rate limit exceeded")
                    mock_service_class.return_value = mock_service
                    
                    result = check_github_status("testuser7")
                    assert result["status"] == GitHubStatus.RATE_LIMITED
                    assert result["connected"] is False
                    assert "rate limit" in result["detail"].lower()

    def test_unreachable_on_timeout(self, app):
        """Should return unreachable on timeout error."""
        with app.app_context():
            from models import User
            from extensions import db
            from utils.encryption import encrypt_token

            user = User(username="testuser8", email="test8@example.com", name="Test User 8")
            user.set_password("password123")
            user.github_token = encrypt_token("timeout-pat")
            user.github_username = "testuser8"
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service.get_user.side_effect = Exception("Connection timed out")
                    mock_service_class.return_value = mock_service
                    
                    result = check_github_status("testuser8")
                    assert result["status"] == GitHubStatus.UNREACHABLE
                    assert result["connected"] is False
                    assert "timeout" in result["detail"].lower() or "unreachable" in result["detail"].lower()


class TestGetGitHubService:
    """Tests for get_github_service function."""

    def test_returns_service_with_user_pat(self, app):
        """Should return GitHubService with user PAT."""
        with app.app_context():
            from models import User
            from extensions import db
            from utils.encryption import encrypt_token

            user = User(username="testuser9", email="test9@example.com", name="Test User 9")
            user.set_password("password123")
            user.github_token = encrypt_token("user-pat-token")
            user.github_username = "testuser9"
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {"GITHUB_TOKEN": "env-token"}):
                from config.config import Config
                Config.GITHUB_TOKEN = "env-token"
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service_class.return_value = mock_service
                    
                    service = get_github_service("testuser9")
                    assert service is not None
                    mock_service_class.assert_called_once()
                    # Check that PATGitHubAuth was called with user token
                    call_args = mock_service_class.call_args[0][0]
                    assert call_args.token == "user-pat-token"

    def test_returns_service_with_env_token(self, app):
        """Should return GitHubService with env token when no user PAT."""
        with app.app_context():
            from models import User
            from extensions import db

            user = User(username="testuser10", email="test10@example.com", name="Test User 10")
            user.set_password("password123")
            user.github_token = ""
            user.github_username = ""
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {"GITHUB_TOKEN": "env-token"}):
                from config.config import Config
                Config.GITHUB_TOKEN = "env-token"
                
                with patch("services.github_status.GitHubService") as mock_service_class:
                    mock_service = MagicMock()
                    mock_service_class.return_value = mock_service
                    
                    service = get_github_service("testuser10")
                    assert service is not None
                    mock_service_class.assert_called_once()
                    call_args = mock_service_class.call_args[0][0]
                    assert call_args.token == "env-token"

    def test_returns_none_when_no_token(self, app):
        """Should return None when no token available."""
        with app.app_context():
            from models import User
            from extensions import db

            user = User(username="testuser11", email="test11@example.com", name="Test User 11")
            user.set_password("password123")
            user.github_token = ""
            user.github_username = ""
            db.session.add(user)
            db.session.commit()

            with patch.dict("os.environ", {}, clear=True):
                from config.config import Config
                Config.GITHUB_TOKEN = ""
                
                service = get_github_service("testuser11")
                assert service is None
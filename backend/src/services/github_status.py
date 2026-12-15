import time
import logging
from models import User
from utils.encryption import decrypt_token
from services.github_auth import PATGitHubAuth
from services.github_service import GitHubService
from config.config import Config

logger = logging.getLogger(__name__)

class GitHubStatus:
    NOT_CONFIGURED = "not_configured"
    HEALTHY = "healthy"
    AUTHENTICATION_FAILED = "authentication_failed"
    RATE_LIMITED = "rate_limited"
    UNREACHABLE = "unreachable"
    ERROR = "error"

def get_github_token_for_user(username: str = None) -> tuple:
    """
    Get GitHub token for a user.
    
    Priority:
    1. Logged-in user's stored encrypted PAT (if username provided)
    2. GITHUB_TOKEN environment variable
    
    Returns:
        tuple: (token, source) where source is 'user_pat' or 'env_token' or None
    """
    if username:
        user = User.query.filter_by(username=username).first()
        if user and user.github_token:
            try:
                token = decrypt_token(user.github_token)
                if token:
                    return token, "user_pat"
            except Exception as e:
                logger.warning(f"Failed to decrypt user GitHub token for {username}: {e}")
    
    if Config.GITHUB_TOKEN:
        return Config.GITHUB_TOKEN, "env_token"
    
    return None, None

def check_github_status(username: str = None, timeout: int = 15) -> dict:
    """
    Check GitHub API status using the best available token.
    
    Args:
        username: Optional username to check user's PAT first
        timeout: Request timeout in seconds
        
    Returns:
        dict with status, connected, detail, latency_ms, source
    """
    token, source = get_github_token_for_user(username)
    
    if not token:
        return {
            "status": GitHubStatus.NOT_CONFIGURED,
            "connected": False,
            "detail": "GitHub not configured. Connect your GitHub account in Settings or set GITHUB_TOKEN environment variable.",
            "latency_ms": 0,
            "source": None,
        }
    
    try:
        auth = PATGitHubAuth(token=token)
        svc = GitHubService(auth)
        start = time.time()
        
        # Use get_user as a health check - it's a simple authenticated call
        result = svc.get_user()
        elapsed = round((time.time() - start) * 1000, 2)
        
        if result:
            return {
                "status": GitHubStatus.HEALTHY,
                "connected": True,
                "detail": f"GitHub connected as {result.get('login', 'unknown')} (via {source})",
                "latency_ms": elapsed,
                "source": source,
                "github_username": result.get('login'),
            }
        else:
            return {
                "status": GitHubStatus.ERROR,
                "connected": False,
                "detail": "GitHub API returned empty response",
                "latency_ms": elapsed,
                "source": source,
            }
            
    except PermissionError as e:
        error_str = str(e).lower()
        if "401" in error_str or "invalid" in error_str or "unauthorized" in error_str:
            status = GitHubStatus.AUTHENTICATION_FAILED
            detail = "GitHub token is invalid or expired"
        elif "403" in error_str or "rate limit" in error_str:
            status = GitHubStatus.RATE_LIMITED
            detail = "GitHub API rate limit exceeded"
        else:
            status = GitHubStatus.AUTHENTICATION_FAILED
            detail = str(e)
        return {
            "status": status,
            "connected": False,
            "detail": detail,
            "latency_ms": 0,
            "source": source,
        }
    except Exception as e:
        error_str = str(e).lower()
        if "timeout" in error_str or "timed out" in error_str:
            status = GitHubStatus.UNREACHABLE
            detail = "GitHub API is unreachable (timeout)"
        else:
            status = GitHubStatus.ERROR
            detail = f"GitHub check failed: {str(e)[:200]}"
        return {
            "status": status,
            "connected": False,
            "detail": detail,
            "latency_ms": 0,
            "source": source,
        }

def get_github_service(username: str = None) -> GitHubService:
    """
    Get an authenticated GitHubService instance using the best available token.
    
    Args:
        username: Optional username to use user's PAT first
        
    Returns:
        GitHubService instance or None if not configured
    """
    token, source = get_github_token_for_user(username)
    if not token:
        return None
    auth = PATGitHubAuth(token=token)
    return GitHubService(auth)
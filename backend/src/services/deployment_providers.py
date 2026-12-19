import os
import logging
import requests
from typing import Dict, Any

logger = logging.getLogger(__name__)


class RenderServiceError(Exception):
    pass


class RenderService:
    """Service to interact with Render API for deployment tracking."""
    
    BASE_URL = "https://api.render.com/v1"
    
    def __init__(self, api_key: str = None, service_id: str = None):
        self.api_key = api_key or os.getenv("RENDER_API_KEY", "")
        self.service_id = service_id or os.getenv("RENDER_SERVICE_ID", "")
        self._session = None
    
    def _get_session(self):
        if not self._session:
            self._session = requests.Session()
            if self.api_key:
                self._session.headers.update({
                    "Authorization": f"Bearer {self.api_key}",
                    "Accept": "application/json",
                })
        return self._session
    
    def is_configured(self) -> bool:
        return bool(self.api_key and self.service_id)
    
    def get_deploys(self, limit: int = 20, cursor: str = None) -> Dict[str, Any]:
        """Fetch deploys for a Render service."""
        if not self.is_configured():
            return {"deploys": [], "error": "Render API not configured"}
        
        try:
            session = self._get_session()
            params = {"limit": limit}
            if cursor:
                params["cursor"] = cursor
            
            resp = session.get(
                f"{self.BASE_URL}/services/{self.service_id}/deploys",
                params=params,
                timeout=15
            )
            
            if resp.status_code == 401:
                raise RenderServiceError("Invalid Render API key")
            if resp.status_code == 403:
                raise RenderServiceError("Render API access forbidden")
            if resp.status_code == 404:
                raise RenderServiceError(f"Service not found: {self.service_id}")
            
            resp.raise_for_status()
            return resp.json()
            
        except requests.RequestException as e:
            logger.error(f"Render API request failed: {e}")
            return {"deploys": [], "error": str(e)}
    
    def get_deploy(self, deploy_id: str) -> Dict[str, Any]:
        """Fetch a single deploy by ID."""
        if not self.is_configured():
            return {"error": "Render API not configured"}
        
        try:
            session = self._get_session()
            resp = session.get(
                f"{self.BASE_URL}/services/{self.service_id}/deploys/{deploy_id}",
                timeout=15
            )
            
            if resp.status_code == 404:
                return {"error": "Deploy not found"}
            
            resp.raise_for_status()
            return resp.json()
            
        except requests.RequestException as e:
            logger.error(f"Render API request failed: {e}")
            return {"error": str(e)}
    
    def get_service_info(self) -> Dict[str, Any]:
        """Fetch service information."""
        if not self.is_configured():
            return {"error": "Render API not configured"}
        
        try:
            session = self._get_session()
            resp = session.get(
                f"{self.BASE_URL}/services/{self.service_id}",
                timeout=15
            )
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"Render API request failed: {e}")
            return {"error": str(e)}


class VercelServiceError(Exception):
    pass


class VercelService:
    """Service to interact with Vercel API for deployment tracking."""
    
    BASE_URL = "https://api.vercel.com"
    
    def __init__(self, api_token: str = None, project_id: str = None, team_id: str = None):
        self.api_token = api_token or os.getenv("VERCEL_API_TOKEN", "")
        self.project_id = project_id or os.getenv("VERCEL_PROJECT_ID", "")
        self.team_id = team_id or os.getenv("VERCEL_TEAM_ID", "")
        self._session = None
    
    def _get_session(self):
        if not self._session:
            self._session = requests.Session()
            if self.api_token:
                self._session.headers.update({
                    "Authorization": f"Bearer {self.api_token}",
                    "Accept": "application/json",
                })
        return self._session
    
    def is_configured(self) -> bool:
        return bool(self.api_token and self.project_id)
    
    def get_deployments(self, limit: int = 20, since: int = None) -> Dict[str, Any]:
        """Fetch deployments for a Vercel project."""
        if not self.is_configured():
            return {"deployments": [], "error": "Vercel API not configured"}
        
        try:
            session = self._get_session()
            params = {
                "projectId": self.project_id,
                "limit": limit,
            }
            if self.team_id:
                params["teamId"] = self.team_id
            if since:
                params["since"] = since
            
            resp = session.get(
                f"{self.BASE_URL}/v6/deployments",
                params=params,
                timeout=15
            )
            
            if resp.status_code == 401:
                raise VercelServiceError("Invalid Vercel API token")
            if resp.status_code == 403:
                raise VercelServiceError("Vercel API access forbidden")
            if resp.status_code == 404:
                raise VercelServiceError(f"Project not found: {self.project_id}")
            
            resp.raise_for_status()
            return resp.json()
            
        except requests.RequestException as e:
            logger.error(f"Vercel API request failed: {e}")
            return {"deployments": [], "error": str(e)}
    
    def get_deployment(self, deployment_id: str) -> Dict[str, Any]:
        """Fetch a single deployment by ID."""
        if not self.is_configured():
            return {"error": "Vercel API not configured"}
        
        try:
            session = self._get_session()
            params = {}
            if self.team_id:
                params["teamId"] = self.team_id
            
            resp = session.get(
                f"{self.BASE_URL}/v13/deployments/{deployment_id}",
                params=params,
                timeout=15
            )
            
            if resp.status_code == 404:
                return {"error": "Deployment not found"}
            
            resp.raise_for_status()
            return resp.json()
            
        except requests.RequestException as e:
            logger.error(f"Vercel API request failed: {e}")
            return {"error": str(e)}
    
    def get_project_info(self) -> Dict[str, Any]:
        """Fetch project information."""
        if not self.is_configured():
            return {"error": "Vercel API not configured"}
        
        try:
            session = self._get_session()
            params = {"projectId": self.project_id}
            if self.team_id:
                params["teamId"] = self.team_id
            
            resp = session.get(
                f"{self.BASE_URL}/v9/projects/{self.project_id}",
                params=params,
                timeout=15
            )
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"Vercel API request failed: {e}")
            return {"error": str(e)}
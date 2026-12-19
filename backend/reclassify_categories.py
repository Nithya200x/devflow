"""
Data fix utilities for reclassifying AI analyses with Unknown/empty category.
Run as: python reclassify_categories.py
"""
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from app import create_app
from extensions import db
from orchestration.models.event_store import AIAnalysisStore
from sqlalchemy import text

# Keywords mapping for category detection
CATEGORY_KEYWORDS = {
    "deployment_failure": [
        "deployment", "build", "pipeline", "ci/cd", "workflow", "github actions",
        "jenkins", "gitlab ci", "circleci", "failed to deploy", "deploy failed"
    ],
    "container_failure": [
        "container", "pod", "kubernetes", "k8s", "docker", "oom", "oomkilled",
        "crashloop", "exit code", "restart", "containerd", "runc"
    ],
    "resource_exhaustion": [
        "cpu", "memory", "disk", "oom", "out of memory", "throttl", "quota",
        "limit", "resource", "capacity", "usage"
    ],
    "network_issue": [
        "network", "dns", "connection", "timeout", "tcp", "http", "tls", "ssl",
        "certificate", "proxy", "load balancer", "ingress", "service mesh"
    ],
    "configuration_error": [
        "config", "configuration", "env", "environment variable", "secret",
        "missing", "invalid", "misconfig", "yaml", "helm", "manifest"
    ],
    "dependency_failure": [
        "dependency", "package", "npm", "pip", "maven", "gradle", "cargo",
        "library", "import", "module", "version conflict"
    ],
    "infrastructure_failure": [
        "node", "cluster", "control plane", "etcd", "api server", "scheduler",
        "kubelet", "cloud", "aws", "gcp", "azure", "vm", "instance"
    ],
}

def classify_root_cause(root_cause: str) -> str:
    """
    Classify a root cause text into a category.
    Returns the category name or 'Unclassified' if no match.
    """
    if not root_cause:
        return "Unclassified"
    
    text = root_cause.lower()
    scores = {}
    
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[category] = score
    
    if not scores:
        return "Unclassified"
    
    # Return category with highest score
    best_category = max(scores, key=scores.get)
    return best_category.replace("_", " ").title()


def reclassify_unknown_categories() -> dict:
    """
    Idempotent data-fix function to reclassify AI analyses with 'Unknown', 'Unclassified', 
    empty, or null category.
    Uses heuristic keyword matching on root_cause text.
    Falls back to 'Unclassified' when truly undeterminable.
    
    Returns:
        Dict with counts: {'updated': N, 'skipped': M, 'unclassified': K}
    """
    # Find analyses with 'Unknown', 'Unclassified', empty, or null category
    analyses = AIAnalysisStore.query.filter(
        (AIAnalysisStore.category == "Unknown") |
        (AIAnalysisStore.category == "Unclassified") |
        (AIAnalysisStore.category == "") |
        (AIAnalysisStore.category.is_(None))
    ).all()
    
    counts = {"updated": 0, "skipped": 0, "unclassified": 0}
    
    for analysis in analyses:
        old_category = analysis.category or ""
        new_category = classify_root_cause(analysis.root_cause)
        
        if new_category != "Unclassified" and new_category != old_category:
            analysis.category = new_category
            counts["updated"] += 1
        elif new_category == "Unclassified" and old_category != "Unclassified":
            analysis.category = "Unclassified"
            counts["unclassified"] += 1
        else:
            counts["skipped"] += 1
        
        if new_category != old_category:
            print(f"Reclassified {analysis.incident_id}: '{old_category}' -> '{analysis.category}' (root_cause: {analysis.root_cause[:80]})")
    
    db.session.commit()
    return counts


def get_category_stats() -> dict:
    """Get current category distribution."""
    result = db.session.execute(text("SELECT category, COUNT(*) FROM ai_analysis GROUP BY category"))
    return {row[0] or "NULL": row[1] for row in result}


if __name__ == "__main__":
    app = create_app(testing=False)
    with app.app_context():
        print("Before reclassification:")
        stats = get_category_stats()
        for cat, count in stats.items():
            print(f"  {cat}: {count}")
        
        print("\nRunning reclassification...")
        counts = reclassify_unknown_categories()
        
        print("\nAfter reclassification:")
        stats = get_category_stats()
        for cat, count in stats.items():
            print(f"  {cat}: {count}")
        
        print(f"\nSummary: {counts}")
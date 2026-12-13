import os
import sys
import argparse
import re

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend", "src"))

from app import create_app
from extensions import db
from models import Project, User


def mask_db_url(url: str) -> str:
    """Mask password in database URL for logging."""
    return re.sub(r'://([^:]+):([^@]+)@', r'://\1:***@', url)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    url = os.getenv("DATABASE_URL", "sqlite:///../backend/database/app.db")
    print(f"Target database: {mask_db_url(url)}")
    if "sqlite" not in url and "localhost" not in url and "127.0.0.1" not in url and not args.force:
        print("Refusing: non-local DB. Use --force to override.")
        sys.exit(1)
    app = create_app(testing=False)
    with app.app_context():
        if not User.query.filter_by(username="demo").first():
            u = User(username="demo", email="demo@example.com", name="Demo", role="developer")
            u.set_password("DemoPass123!")
            db.session.add(u)
        if not Project.query.filter_by(name="Demo Project").first():
            db.session.add(Project(name="Demo Project", repository_url="https://github.com/demo/repo"))
        db.session.commit()
        print("Seeded.")


if __name__ == "__main__":
    main()

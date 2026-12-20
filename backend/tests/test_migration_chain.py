"""Regression test: the migration chain must be linear with a single head that
includes the ai_analysis.category / project_id fix (d9c4e5f6a7b8).

Previously d9c4e5f6a7b8 was a side-branch off f8b3c2d1e4a6 while the mainline
had advanced to 8a3b5c7d9e0f, so `flask db upgrade head` never applied the
ai_analysis columns in production (UndefinedColumn: ai_analysis.category).
"""
import os
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

from app import create_app
from extensions import db
from flask_migrate import upgrade as fm_upgrade

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _script_directory():
    cfg = Config("migrations.ini") if __import__("os").path.exists("migrations.ini") else None
    if cfg is None:
        cfg = Config()
        cfg.set_main_option("script_location", "migrations")
    return ScriptDirectory.from_config(cfg)


def test_single_migration_head():
    heads = _script_directory().get_heads()
    assert len(heads) == 1, f"migration chain is branched, heads={heads}"
    assert heads[0] == "d9c4e5f6a7b8", f"head is {heads[0]}, expected d9c4e5f6a7b8"


def test_upgrade_head_adds_ai_analysis_columns():
    app = create_app(testing=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.app_context():
        db.drop_all()
        fm_upgrade(directory="migrations", revision="head")
        insp = inspect(db.engine)
        cols = {c["name"] for c in insp.get_columns("ai_analysis")}
        assert "category" in cols, "ai_analysis.category missing after upgrade head"
        assert "project_id" in cols, "ai_analysis.project_id missing after upgrade head"
        # branch tables from the mainline must also be present
        user_cols = {c["name"] for c in inspect(db.engine).get_columns("user")}
        assert "name" in user_cols and "email" in user_cols, "8a3b5c7d9e0f not applied"
        inc_cols = {c["name"] for c in inspect(db.engine).get_columns("incident")}
        assert "project_id" in inc_cols, "a1b2c3d4e5f6 not applied"


def test_skip_schema_init_allows_fresh_upgrade(tmp_path):
    """Regression: `flask db upgrade` (Render preDeployCommand) must work on a
    fresh database. create_app() used to call db.create_all() at startup, which
    pre-created every table and made Alembic fail with 'table already exists'.

    With SKIP_STARTUP_SCHEMA_INIT=1 the app must not create tables, so Alembic
    can build the full schema (including ai_analysis.category/project_id).
    """
    db_file = tmp_path / "fresh.db"
    db_url = "sqlite:///" + str(db_file).replace("\\", "/")
    code = (
        "import os, sys\n"
        f"os.environ['DATABASE_URL']={db_url!r}\n"
        "os.environ['SKIP_STARTUP_SCHEMA_INIT']='1'\n"
        "sys.path.insert(0, 'src')\n"
        "from app import create_app\n"
        "from extensions import db\n"
        "from sqlalchemy import inspect\n"
        "app = create_app(testing=True)\n"
        "with app.app_context():\n"
        "    tables = inspect(db.engine).get_table_names()\n"
        "    assert 'user' not in tables and 'ai_analysis' not in tables, "
        "'create_all ran despite SKIP_STARTUP_SCHEMA_INIT'\n"
        "    from flask_migrate import upgrade as fm_upgrade\n"
        "    fm_upgrade(directory='migrations', revision='head')\n"
        "    cols = {c['name'] for c in inspect(db.engine).get_columns('ai_analysis')}\n"
        "    assert 'category' in cols and 'project_id' in cols, 'ai_analysis columns missing'\n"
        "    print('SKIP_UPGRADE_OK')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        env={**os.environ},
    )
    assert result.returncode == 0, result.stderr
    assert "SKIP_UPGRADE_OK" in result.stdout
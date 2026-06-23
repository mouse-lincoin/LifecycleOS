"""initial schema from database_schema.sql

Revision ID: 001_initial
Revises:
Create Date: 2026-06-23
"""

from pathlib import Path

from alembic import op

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_SQL = (Path(__file__).resolve().parents[4] / "database_schema.sql").read_text(encoding="utf-8")


def upgrade() -> None:
    statements = [
        stmt.strip()
        for stmt in SCHEMA_SQL.split(";")
        if stmt.strip() and not stmt.strip().startswith("--")
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS audit_events CASCADE;
        DROP TABLE IF EXISTS eval_results CASCADE;
        DROP TABLE IF EXISTS tool_requests CASCADE;
        DROP TABLE IF EXISTS approvals CASCADE;
        DROP TABLE IF EXISTS risks CASCADE;
        DROP TABLE IF EXISTS artifacts CASCADE;
        DROP TABLE IF EXISTS agent_runs CASCADE;
        DROP TABLE IF EXISTS lifecycle_transitions CASCADE;
        DROP TABLE IF EXISTS lifecycle_runs CASCADE;
        DROP TABLE IF EXISTS lifecycle_records CASCADE;
        DROP TABLE IF EXISTS applications CASCADE;
        DROP TYPE IF EXISTS tool_risk_level CASCADE;
        DROP TYPE IF EXISTS approval_status CASCADE;
        DROP TYPE IF EXISTS risk_status CASCADE;
        DROP TYPE IF EXISTS risk_severity CASCADE;
        DROP TYPE IF EXISTS artifact_status CASCADE;
        DROP TYPE IF EXISTS run_status CASCADE;
        DROP TYPE IF EXISTS lifecycle_phase CASCADE;
        DROP TYPE IF EXISTS app_status CASCADE;
        """
    )

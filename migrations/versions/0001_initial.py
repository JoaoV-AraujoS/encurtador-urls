"""Cria links e eventos de acesso."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "short_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("code", name="uq_short_links_code"),
    )
    op.create_table(
        "access_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("link_id", sa.Integer(), nullable=False),
        sa.Column(
            "accessed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("browser", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["link_id"], ["short_links.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_access_events_link_time", "access_events", ["link_id", "accessed_at"])


def downgrade():
    op.drop_index("ix_access_events_link_time", table_name="access_events")
    op.drop_table("access_events")
    op.drop_table("short_links")

"""Add private app instances and invited user accounts."""

from alembic import op
import sqlalchemy as sa

revision = "0002_my_apps"
down_revision = "0001_catalog"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("ck_users_role", type_="check")
        batch.create_check_constraint("ck_users_role", "role IN ('admin', 'creator', 'user')")
        batch.add_column(sa.Column("start_in_my_apps", sa.Boolean, nullable=False, server_default=sa.false()))

    op.create_table(
        "app_instances",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("application_id", sa.Integer, sa.ForeignKey("applications.id", ondelete="SET NULL")),
        sa.Column("display_name", sa.String(90), nullable=False),
        sa.Column("description", sa.String(240)),
        sa.Column("icon", sa.String(16), nullable=False),
        sa.Column("color", sa.String(16), nullable=False),
        sa.Column("runtime_type", sa.String(24), nullable=False, server_default="external"),
        sa.Column("launch_url", sa.String(2048), nullable=False),
        sa.Column("installed_version", sa.String(40)),
        sa.Column("location_label", sa.String(80)),
        sa.Column("is_pinned", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("last_opened_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.CheckConstraint("runtime_type = 'external'", name="ck_app_instances_runtime"),
    )
    op.create_index("ix_app_instances_owner_id", "app_instances", ["owner_id"])
    op.create_index("ix_app_instances_application_id", "app_instances", ["application_id"])


def downgrade():
    raise RuntimeError("Restore the pre-upgrade backup to return to v0.1.")

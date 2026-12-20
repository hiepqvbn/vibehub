"""Add owner-scoped managed app installations."""

import sqlalchemy as sa
from alembic import op

revision = "0003_managed_runtime"
down_revision = "0002_my_apps"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("app_instances") as batch:
        batch.drop_constraint("ck_app_instances_runtime", type_="check")
        batch.alter_column("launch_url", existing_type=sa.String(2048), nullable=True)
        batch.add_column(sa.Column("runtime_id", sa.Uuid))
        batch.add_column(sa.Column("package_id", sa.Uuid))
        batch.add_column(sa.Column("install_key", sa.Uuid))
        batch.add_column(sa.Column("removed_at", sa.DateTime))
        batch.create_unique_constraint("uq_app_instances_runtime_id", ["runtime_id"])
        batch.create_unique_constraint("uq_app_instances_owner_install", ["owner_id", "install_key"])
        batch.create_check_constraint(
            "ck_app_instances_runtime",
            "(runtime_type = 'external' AND launch_url IS NOT NULL AND runtime_id IS NULL "
            "AND package_id IS NULL AND install_key IS NULL AND removed_at IS NULL) OR "
            "(runtime_type = 'managed_container' AND launch_url IS NULL AND runtime_id IS NOT NULL "
            "AND package_id IS NOT NULL AND install_key IS NOT NULL)",
        )


def downgrade():
    raise RuntimeError("Restore the pre-upgrade backup to return to v0.2.")

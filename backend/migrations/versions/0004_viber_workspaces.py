"""Unify account roles, scope listing visibility, and store account bookmarks."""

import sqlalchemy as sa
from alembic import op

revision = "0004_viber_workspaces"
down_revision = "0003_managed_runtime"
branch_labels = None
depends_on = None


def upgrade():
    # Both roles are valid under the old constraint, so references stay intact.
    op.execute("UPDATE users SET role = 'user' WHERE role = 'creator'")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("ck_users_role", type_="check")
        batch.create_check_constraint("ck_users_role", "role IN ('admin', 'user')")

    op.add_column("applications", sa.Column("visibility", sa.String(8), nullable=False, server_default="private"))
    op.execute("UPDATE applications SET visibility = 'catalog' WHERE status IN ('pending_review', 'published', 'rejected')")
    with op.batch_alter_table("applications") as batch:
        batch.alter_column("category_id", existing_type=sa.Integer(), nullable=True)
        batch.create_check_constraint(
            "ck_applications_visibility",
            "(status = 'draft' AND visibility = 'private') OR "
            "(status IN ('pending_review', 'published', 'rejected') AND visibility = 'catalog') OR "
            "(status = 'archived' AND visibility IN ('private', 'catalog'))",
        )
        batch.create_check_constraint(
            "ck_applications_published_category", "status != 'published' OR category_id IS NOT NULL",
        )

    op.add_column("app_instances", sa.Column("initial_install_name", sa.String(90), nullable=True))
    op.execute("UPDATE app_instances SET initial_install_name = display_name WHERE runtime_type = 'managed_container'")

    op.create_table(
        "saved_applications",
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("application_id", sa.Integer, sa.ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("saved_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    raise RuntimeError("Restore the pre-upgrade catalog backup with the earlier code.")

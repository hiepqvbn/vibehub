"""Track commit-pinned Studio releases and terminal image reviews."""

from alembic import op
import sqlalchemy as sa

revision = "0005_studio_releases"
down_revision = "0004_viber_workspaces"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "studio_releases",
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("repository_url", sa.String(250), nullable=False),
        sa.Column("commit", sa.String(40), nullable=False),
        sa.Column("profile", sa.String(16), nullable=False),
        sa.Column("manifest_document", sa.LargeBinary(), nullable=False),
        sa.Column("manifest_digest", sa.String(71), nullable=False),
        sa.Column("build", sa.JSON(), nullable=False),
        sa.Column("staged_image", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("approved_package_id", sa.Uuid(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("studio_releases")

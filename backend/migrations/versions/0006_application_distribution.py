"""Persist application source identity and approved package associations."""

from alembic import op
import sqlalchemy as sa

revision = "0006_application_distribution"
down_revision = "0005_studio_releases"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("applications", sa.Column("compatibility_report", sa.JSON(none_as_null=True)))
    op.create_table(
        "application_sources",
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("repository_id", sa.BigInteger()),
        sa.Column("repository_key", sa.String(140), nullable=False),
        sa.Column("repository_url", sa.String(250), nullable=False),
        sa.Column("commit", sa.String(40)),
        sa.Column("manifest_version", sa.String(40)),
        sa.Column("release_tag", sa.String(250)),
    )
    op.create_index("ix_application_sources_repository_id", "application_sources", ["repository_id"])
    op.create_index("ix_application_sources_repository_key", "application_sources", ["repository_key"])
    op.create_table(
        "application_packages",
        sa.Column("package_id", sa.Uuid(), primary_key=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id", ondelete="RESTRICT"), nullable=False),
    )
    op.create_index("ix_application_packages_application_id", "application_packages", ["application_id"])
    op.execute("""
        INSERT INTO application_packages (package_id, application_id)
        SELECT approved_package_id, MIN(application_id)
        FROM studio_releases
        WHERE approved_package_id IS NOT NULL
        GROUP BY approved_package_id
        HAVING COUNT(*) = 1
    """)


def downgrade():
    op.drop_table("application_packages")
    op.drop_table("application_sources")
    op.drop_column("applications", "compatibility_report")

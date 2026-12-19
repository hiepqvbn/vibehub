"""Create the catalog, accounts, and sessions."""

from alembic import op
import sqlalchemy as sa

revision = "0001_catalog"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(40), nullable=False, unique=True),
        sa.Column("display_name", sa.String(80), nullable=False),
        sa.Column("role", sa.String(12), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.CheckConstraint("role IN ('admin', 'creator')", name="ck_users_role"),
    )
    op.create_table(
        "login_sessions",
        sa.Column("token_digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_login_sessions_user_id", "login_sessions", ["user_id"])
    op.create_index("ix_login_sessions_expires_at", "login_sessions", ["expires_at"])
    categories = op.create_table(
        "categories",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(60), nullable=False, unique=True),
        sa.Column("description", sa.String(100), nullable=False),
        sa.Column("icon", sa.String(16), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
    )
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(90), nullable=False),
        sa.Column("short_description", sa.String(180), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("problem_statement", sa.Text, nullable=False),
        sa.Column("creator_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category_id", sa.Integer, sa.ForeignKey("categories.id"), nullable=False),
        sa.Column("icon_url", sa.String(2048)),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("license", sa.String(80), nullable=False),
        sa.Column("privacy_information", sa.Text, nullable=False),
        sa.Column("installation_guide", sa.Text, nullable=False),
        sa.Column("tags", sa.JSON, nullable=False),
        sa.Column("features", sa.JSON, nullable=False),
        sa.Column("screenshots", sa.JSON, nullable=False),
        sa.Column("links", sa.JSON, nullable=False),
        sa.Column("platforms", sa.JSON, nullable=False),
        sa.Column("keywords", sa.JSON, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("review_note", sa.Text, nullable=False),
        sa.Column("is_featured", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("published_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'pending_review', 'published', 'rejected', 'archived')",
            name="ck_applications_status",
        ),
        sa.CheckConstraint("NOT is_featured OR status = 'published'", name="ck_applications_featured"),
        sa.CheckConstraint(
            "status != 'published' OR published_at IS NOT NULL", name="ck_applications_published_at",
        ),
    )
    op.create_index("ix_applications_catalog", "applications", ["status", "published_at"])
    op.create_index("ix_applications_category_id", "applications", ["category_id"])
    op.create_index("ix_applications_creator_id", "applications", ["creator_id"])

    initial_categories = [
        ("home-family", "Home & Family", "Home life and routines", "home"),
        ("money", "Money", "Budget and save", "wallet"),
        ("productivity", "Productivity", "Plan and get things done", "checklist"),
        ("health-fitness", "Health & Fitness", "Build healthy habits", "heart"),
        ("learning", "Learning", "Learn something new", "book"),
        ("hobbies", "Hobbies", "Make time for interests", "palette"),
        ("utilities", "Utilities", "Solve little problems", "tools"),
    ]
    op.bulk_insert(categories, [
        {"slug": slug, "name": name, "description": description, "icon": icon, "position": position}
        for position, (slug, name, description, icon) in enumerate(initial_categories, start=1)
    ])


def downgrade():
    op.drop_table("applications")
    op.drop_table("categories")
    op.drop_table("login_sessions")
    op.drop_table("users")

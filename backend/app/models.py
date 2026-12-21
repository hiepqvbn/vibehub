from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, ForeignKey, Index, LargeBinary, String, Text,
    UniqueConstraint, false, true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base, UTCDateTime, utc_now
from app.package_schemas import PackageStatus


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)


class User(Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'user')", name="ck_users_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(12))
    password_hash: Mapped[str] = mapped_column(String(255), deferred=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    start_in_my_apps: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    user: Mapped[User] = relationship(lazy="joined")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    description: Mapped[str] = mapped_column(String(100))
    icon: Mapped[str] = mapped_column(String(16))
    position: Mapped[int]


class Application(Timestamps, Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'pending_review', 'published', 'rejected', 'archived')",
            name="ck_applications_status",
        ),
        CheckConstraint("NOT is_featured OR status = 'published'", name="ck_applications_featured"),
        CheckConstraint(
            "status != 'published' OR published_at IS NOT NULL", name="ck_applications_published_at",
        ),
        CheckConstraint(
            "(status = 'draft' AND visibility = 'private') OR "
            "(status IN ('pending_review', 'published', 'rejected') AND visibility = 'catalog') OR "
            "(status = 'archived' AND visibility IN ('private', 'catalog'))",
            name="ck_applications_visibility",
        ),
        CheckConstraint(
            "status != 'published' OR category_id IS NOT NULL", name="ck_applications_published_category",
        ),
        Index("ix_applications_catalog", "status", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(90))
    short_description: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    problem_statement: Mapped[str] = mapped_column(Text, default="")
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), index=True)
    icon_url: Mapped[str | None] = mapped_column(String(2048))
    version: Mapped[str] = mapped_column(String(40), default="")
    license: Mapped[str] = mapped_column(String(80), default="")
    privacy_information: Mapped[str] = mapped_column(Text, default="")
    installation_guide: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    features: Mapped[list[str]] = mapped_column(JSON, default=list)
    screenshots: Mapped[list[dict]] = mapped_column(JSON, default=list)
    links: Mapped[dict] = mapped_column(JSON, default=dict)
    platforms: Mapped[list[str]] = mapped_column(JSON, default=list)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    visibility: Mapped[str] = mapped_column(String(8), default="private", server_default="private")
    review_note: Mapped[str] = mapped_column(Text, default="")
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revision: Mapped[int] = mapped_column(default=1)
    compatibility_report: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))

    category: Mapped[Category | None] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(lazy="joined")
    package_release: Mapped[StudioRelease | None] = relationship(cascade="all, delete-orphan")
    source: Mapped[ApplicationSource | None] = relationship(cascade="all, delete-orphan")
    approved_packages: Mapped[list[ApplicationPackage]] = relationship(passive_deletes="all")

    __mapper_args__ = {"version_id_col": revision}


class ApplicationSource(Base):
    __tablename__ = "application_sources"

    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True)
    repository_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    repository_key: Mapped[str] = mapped_column(String(140), index=True)
    repository_url: Mapped[str] = mapped_column(String(250))
    commit: Mapped[str | None] = mapped_column(String(40))
    manifest_version: Mapped[str | None] = mapped_column(String(40))
    release_tag: Mapped[str | None] = mapped_column(String(250))


class ApplicationPackage(Base):
    __tablename__ = "application_packages"

    # The agent owns this UUID. The catalog holds only its reviewed association.
    package_id: Mapped[UUID] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="RESTRICT"), index=True)


class StudioRelease(Base):
    __tablename__ = "studio_releases"

    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True)
    repository_url: Mapped[str] = mapped_column(String(250))
    commit: Mapped[str] = mapped_column(String(40))
    profile: Mapped[str] = mapped_column(String(16))
    manifest_document: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    manifest_digest: Mapped[str] = mapped_column(String(71))
    build: Mapped[dict] = mapped_column(JSON, default=dict)
    staged_image: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    approved_package_id: Mapped[UUID | None]
    revision: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": revision}

    @property
    def status(self) -> PackageStatus:
        if self.approved_package_id is not None:
            return "approved"
        return "awaiting_approval" if self.staged_image is not None else "awaiting_image"


class SavedApplication(Base):
    __tablename__ = "saved_applications"

    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class AppInstance(Timestamps, Base):
    __tablename__ = "app_instances"
    __table_args__ = (
        CheckConstraint(
            "(runtime_type = 'external' AND launch_url IS NOT NULL AND runtime_id IS NULL "
            "AND package_id IS NULL AND install_key IS NULL AND removed_at IS NULL) OR "
            "(runtime_type = 'managed_container' AND launch_url IS NULL AND runtime_id IS NOT NULL "
            "AND package_id IS NOT NULL AND install_key IS NOT NULL)",
            name="ck_app_instances_runtime",
        ),
        UniqueConstraint("owner_id", "install_key", name="uq_app_instances_owner_install"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), index=True,
    )
    application: Mapped[Application | None] = relationship()
    display_name: Mapped[str] = mapped_column(String(90))
    description: Mapped[str | None] = mapped_column(String(240))
    icon: Mapped[str] = mapped_column(String(16), default="initials")
    color: Mapped[str] = mapped_column(String(16), default="indigo")
    runtime_type: Mapped[str] = mapped_column(String(24), default="external", server_default="external")
    launch_url: Mapped[str | None] = mapped_column(String(2048))
    installed_version: Mapped[str | None] = mapped_column(String(40))
    location_label: Mapped[str | None] = mapped_column(String(80))
    is_pinned: Mapped[bool] = mapped_column(default=False, server_default=false())
    last_opened_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    runtime_id: Mapped[UUID | None] = mapped_column(unique=True)
    package_id: Mapped[UUID | None]
    install_key: Mapped[UUID | None]
    initial_install_name: Mapped[str | None] = mapped_column(String(90))
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

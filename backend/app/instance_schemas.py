import re
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import unquote_plus

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, UUID4

from app.schemas import CategoryView, Icon, Input, Slug, http_url
from runtime_agent.protocol import Availability, PackageSummary, RuntimeView

InstanceIcon = Literal["initials", "catalog", "box", "heart", "wallet", "photos", "video", "tools"]
InstanceColor = Literal["indigo", "blue", "mint", "rose", "amber", "slate"]


def launch_url(value: str) -> str:
    url = http_url(value)
    private_keys = {"auth", "authorization", "credential", "credentials", "jwt", "secret", "signature",
                    "key", "code", "sig", "session", "sessionid", "password", "passwd", "apikey", "token"}
    for part in re.split(r"[?&#;]", "&".join(filter(None, (url.query, url.fragment)))):
        key, separator, _ = part.partition("=")
        if separator:
            key = unquote_plus(key).casefold()
            normalized = re.sub(r"[^a-z0-9]", "", key)
            if normalized in private_keys or any(word in normalized for word in ("token", "password", "secret", "apikey")):
                raise ValueError("Use an app address without credentials, tokens, or signed access links.")
    return str(url)


LaunchUrl = Annotated[str, BeforeValidator(launch_url), Field(max_length=2048)]


class InstanceInput(Input):
    display_name: str = Field(min_length=1, max_length=90)
    launch_url: LaunchUrl
    description: str | None = Field(default=None, max_length=240)
    location_label: str | None = Field(default=None, max_length=80)
    installed_version: str | None = Field(default=None, max_length=40)
    application_slug: Slug | None = None
    icon: InstanceIcon = "initials"
    color: InstanceColor = "indigo"


class PinInput(Input):
    is_pinned: bool


class InstanceName(Input):
    display_name: str = Field(min_length=1, max_length=90)


class InstallInput(Input):
    package_id: UUID4
    install_key: UUID4
    display_name: str | None = Field(default=None, max_length=90)
    application_id: int | None = Field(default=None, gt=0)


class InstallStatusInput(Input):
    install_key: UUID4


class InstanceCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    display_name: str
    application_name: str | None = None
    description: str | None
    location_label: str | None
    icon: InstanceIcon
    color: InstanceColor
    runtime_type: Literal["external", "managed_container"]
    installed_version: str | None
    managed: RuntimeView | None = None
    is_pinned: bool
    last_opened_at: datetime | None
    created_at: datetime
    catalog_icon_url: str | None = None
    catalog_icon: Icon | None = None


class InstanceDetail(InstanceCard):
    launch_url: str | None
    application_slug: str | None = None
    updated_at: datetime


class InstallListing(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon_url: str | None
    category: CategoryView | None


class InstallOptions(BaseModel):
    enabled: bool = False
    gui_approval: bool = False
    reason: str | None = None
    availability: Availability | None = None
    approved_packages: int | None = None
    application: InstallListing | None = None
    installable_applications: list[int] = Field(default_factory=list)
    packages: list[PackageSummary] = Field(default_factory=list)
    instances: list[InstanceCard] = Field(default_factory=list)


class LaunchDestination(BaseModel):
    url: str

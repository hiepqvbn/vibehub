import ipaddress
import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel, BeforeValidator, ConfigDict, Field, HttpUrl, StringConstraints, UUID4,
    field_validator, model_validator,
)

from app.core.text import folded
from app.package_schemas import HostingStatus, PackageStatus, ReleaseView, SourcePin
from app.source_schemas import CompatibilityReport, RepositorySource

Role = Literal["admin", "user"]
Status = Literal["draft", "pending_review", "published", "rejected", "archived"]
Visibility = Literal["private", "catalog"]
Icon = Literal["home", "wallet", "checklist", "heart", "book", "palette", "tools"]
Platform = Literal["web", "ios", "android", "macos", "windows", "linux"]
Method = Literal["browser", "download", "source", "self_host", "managed"]
Sort = Literal["recent", "name"]
StudioAction = Literal["submit", "withdraw", "archive", "restore"]
ModerationAction = Literal["publish", "reject", "archive"]


def http_url(value: str) -> HttpUrl:
    if not isinstance(value, str):
        raise ValueError("Enter a URL.")
    value = value.strip()
    if any(character.isspace() or ord(character) < 32 or character == "\\" for character in value):
        raise ValueError("URLs cannot contain spaces, control characters or backslashes.")
    if not value.lower().startswith(("https://", "http://")):
        raise ValueError("Enter an HTTP or HTTPS URL.")
    try:
        url = HttpUrl(value)
    except ValueError:
        raise ValueError("Enter a valid HTTP or HTTPS URL.") from None
    if url.username is not None or url.password is not None:
        raise ValueError("Remove credentials from the URL.")
    return url


def public_url(value: str) -> str:
    url = http_url(value)
    host = (url.host or "").strip("[]").rstrip(".").lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
            raise ValueError("Use a public hostname.")
    else:
        if not address.is_global or address.is_multicast:
            raise ValueError("Use a public hostname or IP address.")
    return str(url)


PublicUrl = Annotated[str, BeforeValidator(public_url), Field(max_length=2048)]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,39}$"),
]
NewPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Tag = Annotated[str, StringConstraints(min_length=1, max_length=40)]
Feature = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Keyword = Annotated[str, StringConstraints(min_length=1, max_length=100)]
Slug = Annotated[str, StringConstraints(max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Username
    password: str = Field(min_length=1, max_length=128)


class AccountInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Username
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    password: NewPassword


class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    display_name: str
    role: Role
    is_active: bool


class CreateAccountInput(AccountInput):
    role: Role = "user"


class RegisterInput(AccountInput):
    confirm_password: NewPassword

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, value, info):
        if "password" in info.data and value != info.data["password"]:
            raise ValueError("Passwords must match.")
        return value


class PasswordPolicy(BaseModel):
    minimum_length: int


class RegistrationPolicy(PasswordPolicy):
    enabled: bool


class AdminSettings(PasswordPolicy):
    profile: Literal["local", "demo"]
    registration_enabled: bool
    session_hours: int
    lan_enabled: bool


class SessionAccount(AccountView):
    start_in_my_apps: bool


class AccountPreferences(Input):
    start_in_my_apps: bool


class AccessInput(Input):
    is_active: bool


class RoleInput(Input):
    role: Role


class CategoryInput(Input):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=100)
    icon: Icon = "tools"
    position: int = Field(default=100, ge=0, le=1000)


class CategoryView(CategoryInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str


class Links(Input):
    live: PublicUrl | None = None
    download: PublicUrl | None = None
    repository: PublicUrl | None = None
    documentation: PublicUrl | None = None
    self_host: PublicUrl | None = None

    @field_validator("repository", "download")
    @classmethod
    def github_links(cls, value, info):
        if value is None:
            return None
        url = HttpUrl(value)
        repository_path = r"/[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+"
        path = repository_path if info.field_name == "repository" else repository_path + r"/releases(?:/[^?#]*)?"
        if url.scheme != "https" or url.host != "github.com" or url.port != 443 or not re.fullmatch(
            path + r"/?", url.path or "",
        ) or url.query or url.fragment:
            label = "repository" if info.field_name == "repository" else "Releases or release asset"
            raise ValueError(f"Enter a GitHub {label} URL.")
        return value

    @model_validator(mode="after")
    def releases_belong_to_repository(self):
        if self.repository and self.download:
            repo = (HttpUrl(self.repository).path or "").strip("/").casefold().removesuffix(".git")
            release_repo = "/".join((HttpUrl(self.download).path or "").strip("/").split("/")[:2]).casefold()
            if repo != release_repo:
                raise ValueError("The release must belong to the listed GitHub repository.")
        return self


class Screenshot(Input):
    url: PublicUrl
    alt: str = Field(min_length=1, max_length=160)


class AppInput(Input):
    name: str = Field(min_length=1, max_length=90)
    short_description: str = Field(default="", max_length=180)
    category_id: int | None = Field(default=None, gt=0)
    description: str = Field(default="", max_length=6000)
    problem_statement: str = Field(default="", max_length=2000)
    icon_url: PublicUrl | None = None
    version: str = Field(default="", max_length=40)
    license: str = Field(default="", max_length=80)
    privacy_information: str = Field(default="", max_length=2500)
    installation_guide: str = Field(default="", max_length=9000)
    tags: list[Tag] = Field(default_factory=list, max_length=12)
    features: list[Feature] = Field(default_factory=list, max_length=12)
    screenshots: list[Screenshot] = Field(default_factory=list, max_length=8)
    links: Links = Field(default_factory=Links)
    platforms: list[Platform] = Field(default_factory=list, max_length=6)
    keywords: list[Keyword] = Field(default_factory=list, max_length=20)

    @field_validator("tags", "features", "platforms", "keywords")
    @classmethod
    def unique_values(cls, items):
        values: dict[str, str] = {}
        for item in items:
            values.setdefault(folded(item), item)
        return list(values.values())


class AppCreate(AppInput):
    source: SourcePin | None = None
    preview_id: UUID4 | None = None
    separate_import: bool = False


class AppUpdate(AppInput):
    revision: int = Field(ge=1)


class Transition(Input):
    action: StudioAction
    revision: int = Field(ge=1)


class ModerationTransition(Input):
    action: ModerationAction
    revision: int = Field(ge=1)
    note: str = Field(default="", max_length=1500)


class FeatureInput(Input):
    is_featured: bool
    revision: int = Field(ge=1)


class ListingCard(BaseModel):
    slug: str
    name: str
    short_description: str
    creator: str
    category: CategoryView | None
    icon_url: str | None
    tags: list[str]
    platforms: list[Platform]
    methods: list[Method]
    installable: bool = False
    is_featured: bool
    published_at: datetime | None
    updated_at: datetime


class AppCard(ListingCard):
    category: CategoryView


class ListingDetail(ListingCard):
    description: str
    problem_statement: str
    features: list[str]
    screenshots: list[Screenshot]
    links: Links
    version: str
    license: str
    privacy_information: str
    installation_guide: str


class AppDetail(ListingDetail):
    category: CategoryView
    related: list[AppCard] = Field(default_factory=list)


class ManagedCard(ListingCard):
    id: int
    status: Status
    visibility: Visibility
    package_status: PackageStatus = "untracked"
    hosting_status: HostingStatus = "unchecked"


class ManagedApp(ListingDetail):
    id: int
    status: Status
    visibility: Visibility
    revision: int
    keywords: list[str]
    review_note: str
    package_release: ReleaseView | None = None
    source_repository: RepositorySource | None = None
    compatibility_report: CompatibilityReport | None = None


class CatalogView(BaseModel):
    categories: list[CategoryView]
    tags: list[str]
    demo: bool
    installation_eligible: bool = False


class AppQuery(Input):
    q: str = Field(default="", max_length=160)
    category: Slug | None = None
    tag: str = Field(default="", max_length=40)
    method: Method | None = None
    installable: bool = False
    platform: Platform | None = None
    sort: Sort = "recent"
    featured: bool | None = None
    page: int = Field(default=1, ge=1, le=10000)
    size: int = Field(default=12, ge=1, le=48)
    slugs: list[Slug] = Field(default_factory=list, max_length=48)


class AppPage(BaseModel):
    items: list[AppCard]
    total: int
    page: int
    size: int


class BookmarkImport(Input):
    account_id: int = Field(gt=0)
    slugs: list[Slug] = Field(max_length=200)


class BookmarkImportResult(BaseModel):
    imported: int
    available: int

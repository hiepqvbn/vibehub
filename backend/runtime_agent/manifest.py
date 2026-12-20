import re
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

import yaml
from pydantic import (
    BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, ValidationError, field_validator, model_validator,
)
from yaml.constructor import ConstructorError

MAX_MANIFEST_SIZE = 64 * 1024
Architecture = Literal["arm64", "amd64"]
Profile = Literal["local", "inventory-v03"]
EnvKey = Annotated[str, StringConstraints(pattern=r"^[A-Z_][A-Z0-9_]{0,63}$")]
Label = Annotated[str, StringConstraints(min_length=1, max_length=90)]
StorageName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,31}$")]


class ManifestError(ValueError):
    pass


class FieldSet(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


def relative_path(value: str) -> str:
    if (not re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*", value)
            or ".." in PurePosixPath(value).parts or len(value) > 200):
        raise ValueError("Use a relative package path without parent directories.")
    return value


class Application(FieldSet):
    id: str = Field(max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*){2,}$")
    name: Label
    version: str = Field(
        max_length=40,
        pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$",
    )
    description: Annotated[str, StringConstraints(min_length=1, max_length=240)] | None = None
    license: Label | None = None
    repository: HttpUrl | None = None

    @field_validator("repository")
    @classmethod
    def no_credentials(cls, url: HttpUrl | None) -> HttpUrl | None:
        if url is not None and (url.username is not None or url.password is not None):
            raise ValueError("Remove credentials from the repository URL.")
        return url


class Build(FieldSet):
    context: str
    dockerfile: str

    _paths = field_validator("context", "dockerfile")(relative_path)


class Package(FieldSet):
    architectures: list[Architecture] = Field(min_length=1, max_length=2)
    image: str | None = Field(default=None, max_length=255, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/@-]*$")
    build: Build | None = None

    @model_validator(mode="after")
    def check_artifact(self):
        if (self.image is None) == (self.build is None):
            raise ValueError("Provide either an image reference or build recipe metadata.")
        if len(set(self.architectures)) != len(self.architectures):
            raise ValueError("List each architecture once.")
        return self


class HTTP(FieldSet):
    internal_port: int = Field(ge=1, le=65535)
    health_path: str = Field(max_length=200, pattern=r"^/([a-zA-Z0-9_.~-]+/)*[a-zA-Z0-9_.~-]*$")

    @field_validator("health_path")
    @classmethod
    def check_path(cls, value: str) -> str:
        if {".", ".."} & set(value.split("/")):
            raise ValueError("Use a literal HTTP path without dot segments.")
        return value


class Storage(FieldSet):
    name: StorageName
    path: str = Field(max_length=200, pattern=r"^(/[a-zA-Z0-9_.-]+)+$")
    config_key: EnvKey | None = None

    @field_validator("path")
    @classmethod
    def check_path(cls, value: str) -> str:
        parts = value.split("/")[1:]
        if (parts[0] in {"dev", "proc", "sys", "run", "tmp", "etc"}
                or {".", ".."} & set(parts)
                or parts[:2] == ["var", "run"] or parts[:3] == ["var", "lib", "docker"]):
            raise ValueError("Choose a dedicated data directory outside system and temporary paths.")
        return value


class Variable(FieldSet):
    key: EnvKey
    required: bool = False
    secret: bool = False


class Resources(FieldSet):
    memory_mib: int | None = Field(default=None, gt=0)
    cpu_cores: float | None = Field(default=None, gt=0, allow_inf_nan=False)


class Network(FieldSet):
    ingress: Literal["loopback", "instance_gateway"]
    egress: Literal["deny", "allow"]


class Authentication(FieldSet):
    mode: Literal["none", "standalone"]


class Upgrade(FieldSet):
    instructions: str
    database_migration: Literal["on_start", "manual", "none"] = "none"
    backup_required: bool = True

    _instructions = field_validator("instructions")(relative_path)


class Manifest(FieldSet):
    spec_version: Literal["0.1"]
    app: Application
    package: Package
    http: HTTP
    storage: list[Storage] = Field(default_factory=list, max_length=8)
    configuration: list[Variable] = Field(default_factory=list, max_length=32)
    resources: Resources | None = None
    network: Network
    authentication: Authentication
    capabilities: list[Literal["health", "backup", "upgrade"]] = Field(min_length=1, max_length=3)
    upgrade: Upgrade | None = None

    @model_validator(mode="after")
    def check_contract(self):
        if "health" not in self.capabilities or len(self.capabilities) != len(set(self.capabilities)):
            raise ValueError("Declare health and list each capability once.")
        variables = {var.key: var for var in self.configuration}
        if len(variables) != len(self.configuration):
            raise ValueError("Configuration keys must be unique.")
        if len({volume.name for volume in self.storage}) != len(self.storage):
            raise ValueError("Storage names must be unique.")
        paths = sorted(volume.path + "/" for volume in self.storage)
        if any(right.startswith(left) for left, right in zip(paths, paths[1:])):
            raise ValueError("Storage mount paths must be distinct and cannot overlap.")
        for volume in self.storage:
            if volume.config_key and (
                volume.config_key not in variables or variables[volume.config_key].secret
            ):
                raise ValueError("A storage configuration key must be declared and non-secret.")
        return self

    def local_authentication(self, profile: Profile) -> Literal["none", "standalone"]:
        if profile == "inventory-v03":
            if (
                (self.app.id, self.app.version, self.package.architectures) !=
                ("local.hiepqvbn.inventory", "1.2.0", ["arm64"])
                or self.http != HTTP(internal_port=8787, health_path="/api/health")
                or self.storage != [Storage(name="app-data", path="/data", config_key="INVENTORY_DATA_DIR")]
                or self.network != Network(ingress="instance_gateway", egress="deny")
                or self.authentication.mode != "standalone"
                or {variable.key for variable in self.configuration} != {
                    "INVENTORY_DATA_DIR", "INVENTORY_DB_PATH", "INVENTORY_HOST", "INVENTORY_PORT",
                }
                or any(variable.required or variable.secret for variable in self.configuration)
            ):
                raise ManifestError("The Inventory v0.3 profile applies only to the reviewed Inventory 1.2.0 draft contract.")
            return "none"
        if self.network != Network(ingress="loopback", egress="deny"):
            raise ManifestError("This runtime requires loopback ingress and denied egress. Review the package profile.")
        return self.authentication.mode


class ManifestLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            event = self.peek_event()
            raise ConstructorError(None, None, "YAML aliases are unsupported", event.start_mark)
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                raise ConstructorError(None, None, "Expected a unique text key", key_node.start_mark)
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def parse_manifest(document: str | bytes) -> Manifest:
    try:
        if isinstance(document, str):
            document = document.encode("utf-8")
        if len(document) > MAX_MANIFEST_SIZE:
            raise ManifestError("The manifest exceeds 64 KiB.")
        return Manifest.model_validate(yaml.load(document, Loader=ManifestLoader))
    except UnicodeError:
        raise ManifestError("Use a valid UTF-8 YAML manifest.") from None
    except (yaml.YAMLError, RecursionError) as error:
        mark = getattr(error, "problem_mark", None)
        location = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ManifestError(f"Read a single valid YAML manifest{location}.") from None
    except ValidationError as error:
        details = []
        for issue in error.errors(include_input=False, include_url=False)[:12]:
            loc = issue["loc"]
            if issue["type"] == "extra_forbidden":
                loc = loc[:-1]  # Unknown keys can contain arbitrary submitted text.
            details.append(f"{'.'.join(map(str, loc)) or 'manifest'}: {issue['msg']}")
        raise ManifestError("\n".join(dict.fromkeys(details))) from None


def load_manifest(path: Path) -> Manifest:
    with path.open("rb") as file:
        return parse_manifest(file.read(MAX_MANIFEST_SIZE + 1))

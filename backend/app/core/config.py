from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
PRIVATE_NETWORKS = tuple(IPv4Network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VIBEHUB_", env_file=ROOT / ".env", extra="ignore",
    )

    profile: Literal["local", "demo"] = "local"
    frontend_port: int = Field(default=5175, ge=1024, le=65535)
    backend_port: int = Field(default=8800, ge=1024, le=65535)
    lan_ip: IPv4Address | None = None
    data_dir: Path = ROOT / "data"
    database_url: SecretStr | None = None
    session_hours: int = Field(default=12, ge=1, le=72)
    password_min_length: int = Field(default=12, ge=1, le=128)
    self_registration: bool = True
    runtime_operator: str = Field(default="", pattern=r"^([a-z0-9][a-z0-9_.-]{2,39})?$")
    runtime_port_start: int = Field(default=19000, ge=1024, le=65535)
    runtime_port_end: int = Field(default=19999, ge=1024, le=65535)
    runtime_docker_socket: Path = Path("/var/run/docker.sock")
    runtime_gui_approval: bool = False

    @field_validator("lan_ip", mode="before")
    @classmethod
    def empty_lan_ip(cls, value):
        return None if value == "" else value

    @field_validator("lan_ip")
    @classmethod
    def check_lan_ip(cls, address: IPv4Address | None) -> IPv4Address | None:
        if address is not None and not any(address in network for network in PRIVATE_NETWORKS):
            raise ValueError("VIBEHUB_LAN_IP must be the Mac's private LAN IPv4 address.")
        return address

    @model_validator(mode="after")
    def check_local_settings(self):
        if self.frontend_port == self.backend_port:
            raise ValueError("Frontend and backend ports must be different.")
        if self.runtime_port_start > self.runtime_port_end:
            raise ValueError("The runtime port range must run from the lower port to the higher port.")
        if self.profile == "demo" and self.database_url is not None:
            raise ValueError("The demo profile uses its own SQLite file. Unset VIBEHUB_DATABASE_URL.")
        path = self.sqlite_path
        demo_path = (ROOT / self.data_dir).resolve() / "demo.sqlite3"
        if self.profile == "demo" and demo_path.is_symlink():
            raise ValueError("The demo database must be a separate file.")
        if self.profile == "local" and path and (
            path.name.casefold() == "demo.sqlite3" or path == demo_path.resolve()
        ):
            raise ValueError("Use the demo profile to open the demo database.")
        return self

    @property
    def db_url(self) -> URL:
        if self.database_url is not None:
            return make_url(self.database_url.get_secret_value())
        directory = (ROOT / self.data_dir).resolve()
        filename = "demo.sqlite3" if self.profile == "demo" else "vibehub.sqlite3"
        return URL.create("sqlite+pysqlite", database=str(directory / filename))

    @property
    def sqlite_path(self) -> Path | None:
        url = self.db_url
        if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
            return Path(url.database).resolve()
        return None

    @property
    def runtime_directory(self) -> Path:
        return (ROOT / self.data_dir).resolve() / "runtime"

    @property
    def allowed_origins(self) -> set[str]:
        origins = {
            f"http://{host}:{port}"
            for host in ("127.0.0.1", "localhost")
            for port in (self.frontend_port, self.backend_port)
        }
        if self.lan_ip is not None:
            origins.add(f"http://{self.lan_ip}:{self.frontend_port}")
        return origins

    @property
    def allowed_hosts(self) -> list[str]:
        hosts = ["127.0.0.1", "localhost"]
        if self.lan_ip is not None:
            hosts.append(str(self.lan_ip))
        return hosts

    @property
    def cookie_name(self) -> str:
        return "vibehub_demo_session" if self.profile == "demo" else "vibehub_session"

    @property
    def registration_enabled(self) -> bool:
        return self.profile == "local" and self.self_registration

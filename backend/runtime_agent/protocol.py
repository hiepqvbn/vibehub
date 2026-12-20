"""Shared, Docker-free contract and client for the local control socket."""

import json
import os
import socket
import stat
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, UUID4, ValidationError

MAX_REQUEST = 8192
MAX_RESPONSE = 262144
INSPECT_BATCH = 32
UNAVAILABLE = "The local runtime agent is unavailable. Start it on this Mac and try again."
DOCKER_OFFLINE = "Docker Desktop is unavailable. Start it and try again."

State = Literal[
    "installing", "starting", "running", "stopped", "unhealthy", "error", "unavailable", "removing", "removed",
]
DesiredState = Literal["running", "stopped", "removed"]
Lifecycle = Literal["start", "stop", "restart", "recreate", "remove"]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Query(Message):
    operation: Literal["status", "packages"]


class Inspect(Message):
    operation: Literal["inspect"] = "inspect"
    ids: list[UUID4] = Field(max_length=INSPECT_BATCH)


class Action(Message):
    operation: Literal["install", "start", "stop", "restart", "recreate", "remove"]
    instance_id: UUID4
    package_id: UUID4


class Measure(Message):
    operation: Literal["measure"] = "measure"
    instance_id: UUID4


Command = Annotated[Query | Inspect | Action | Measure, Field(discriminator="operation")]


class Request(Message):
    token: str = Field(min_length=43, max_length=43)
    command: Command


class Availability(Message):
    available: bool
    reason: str | None = None
    architecture: str | None = None


class PackageSummary(Message):
    id: UUID4
    app_id: str
    name: str
    version: str
    catalog_slug: str | None = None
    authentication: Literal["none", "standalone"]
    available: bool
    reason: str | None = None


class Packages(Message):
    availability: Availability
    packages: list[PackageSummary]


class RuntimeView(Message):
    state: State
    desired_state: DesiredState
    health: bool | None = None
    state_changed_at: datetime | None = None
    error: str | None = None


class Snapshot(RuntimeView):
    port: int | None = Field(default=None, ge=1024, le=65535)


Snapshots = dict[UUID4, Snapshot]


class Usage(Message):
    cpu_percent: float | None = None
    memory_bytes: int | None = None
    uptime_seconds: int | None = None


class AgentError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def check_private(path: Path, *, directory: bool = False, socket_file: bool = False) -> None:
    info = path.lstat()
    matches_type = stat.S_ISDIR if directory else stat.S_ISSOCK if socket_file else stat.S_ISREG
    if not matches_type(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("The runtime directory, socket and credentials must be private to this user.")


class LocalAgent:
    def __init__(self, directory: Path):
        self.directory = directory

    def call[T](self, command: Command, response: type[T], *, timeout: float = 7) -> T:
        token_path = self.directory / "token"
        socket_path = self.directory / "agent.sock"
        try:
            check_private(self.directory, directory=True)
            check_private(token_path)
            check_private(socket_path, socket_file=True)
            message = Request(token=token_path.read_text().strip(), command=command)
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(timeout)
                connection.connect(str(socket_path))
                connection.sendall(message.model_dump_json().encode() + b"\n")
                with connection.makefile("rb") as stream:
                    frame = stream.readline(MAX_RESPONSE + 1)
            if len(frame) > MAX_RESPONSE or not frame.endswith(b"\n"):
                raise ValueError("Invalid runtime response")
            data = json.loads(frame)
            if not isinstance(data, dict):
                raise ValueError("Invalid runtime response")
            if "result" not in data:
                raise AgentError(data["status"], data["detail"])
            return TypeAdapter(response).validate_python(data["result"])
        except (OSError, ValueError, KeyError, ValidationError):
            raise AgentError(503, UNAVAILABLE) from None

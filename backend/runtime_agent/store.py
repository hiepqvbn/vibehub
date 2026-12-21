import fcntl
import json
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import Field, StringConstraints, UUID4

from .manifest import Architecture, Manifest, Profile
from .protocol import AgentError, DesiredState, Message, check_private

ImageId = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
CatalogSlug = Annotated[str, StringConstraints(max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
NON_ROOT_USER = r"^[1-9][0-9]*:[1-9][0-9]*$"
NonRootUser = Annotated[str, StringConstraints(pattern=NON_ROOT_USER)]


def now() -> datetime:
    return datetime.now(UTC)


class Approval(Message):
    id: UUID4
    manifest: Manifest
    profile: Profile
    architecture: Architecture
    image_id: ImageId
    relay_image_id: ImageId
    user: NonRootUser
    catalog_slug: CatalogSlug | None = None
    artifact_digest: ImageId | None = None
    approved: bool = True
    approved_at: datetime = Field(default_factory=now)

    def same_package(self, other: "Approval") -> bool:
        generated = {"id", "approved_at"}
        return self.model_dump(exclude=generated) == other.model_dump(exclude=generated)


class Record(Message):
    id: UUID4
    package_id: UUID4
    desired_state: DesiredState = "running"
    updated_at: datetime = Field(default_factory=now)
    port: int | None = None
    container_id: str | None = None
    relay_id: str | None = None
    storage_ready: bool = False
    retired: bool = False
    last_error: str | None = None


class Store:
    def __init__(self, directory: Path):
        self.directory = directory

    def prepare(self) -> None:
        self.directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        check_private(self.directory, directory=True)

    @contextmanager
    def lock(self, name: str) -> Iterator[None]:
        self.prepare()
        fd = os.open(self.directory / (name + ".lock"), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise AgentError(409, f"The runtime {name} is already in use.") from None
            yield

    def write(self, path: Path, text: str) -> None:
        fd, name = tempfile.mkstemp(dir=self.directory, prefix=".staging-")
        try:
            with os.fdopen(fd, "w") as file:
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)

    def identity(self) -> tuple[str, str]:
        identity = self.directory / "identity.json"
        token = self.directory / "token"
        if not identity.exists():
            self.write(identity, json.dumps({"namespace": uuid4().hex}))
        if not token.exists():
            self.write(token, token_urlsafe(32))
        check_private(identity)
        check_private(token)
        return UUID(hex=json.loads(identity.read_text())["namespace"]).hex, token.read_text().strip()

    def get[T: Message](self, kind: str, id: UUID, model: type[T]) -> T | None:
        path = self.directory / f"{kind}-{id.hex}.json"
        try:
            check_private(path)
            return model.model_validate_json(path.read_bytes())
        except FileNotFoundError:
            return None

    def package(self, id: UUID) -> Approval | None:
        return self.get("package", id, Approval)

    def record(self, id: UUID) -> Record | None:
        return self.get("instance", id, Record)

    def packages(self) -> Iterator[Approval]:
        for path in sorted(self.directory.glob("package-*.json")):
            check_private(path)
            yield Approval.model_validate_json(path.read_bytes())

    def reserved_ports(self, id: UUID) -> set[int]:
        ports = set()
        for path in self.directory.glob("instance-*.json"):
            check_private(path)
            record = Record.model_validate_json(path.read_bytes())
            if not record.retired and record.id != id and record.port is not None:
                ports.add(record.port)
        return ports

    def register(self, new: Approval) -> Approval:
        with self.lock("registry"):
            for old in self.packages():
                if old.same_package(new):
                    return old
            self.write(self.directory / f"package-{new.id.hex}.json", new.model_dump_json(indent=2))
        return new

    def save(self, record: Record) -> None:
        self.write(self.directory / f"instance-{record.id.hex}.json", record.model_dump_json())

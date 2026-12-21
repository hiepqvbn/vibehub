"""Private-OS-user staging and exact package review for optional web approval."""

from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import UUID4

from .docker_host import DOCKER_ERRORS, local_engine, operation_error
from .manifest import MAX_MANIFEST_SIZE, ManifestError, Profile, parse_manifest
from .protocol import AgentError, ApproveCandidate, CandidateSummary, Candidates, Digest, Message, PackageReview
from .store import Approval, Store


class Candidate(Message):
    id: UUID4
    proposal: Approval
    manifest_digest: Digest
    approved_package_id: UUID4 | None = None

    def review(self) -> PackageReview:
        token = sha256(self.model_dump_json(exclude={"approved_package_id"}).encode()).hexdigest()
        return review_package(self.proposal, id=self.id, manifest_digest=self.manifest_digest, review_token=f"sha256:{token}")


def review_package(package: Approval, **updates) -> PackageReview:
    fields = package.model_dump(include={"id", "manifest", "profile", "architecture", "image_id", "relay_image_id"})
    return PackageReview.model_validate({**fields, **updates})


def save(store: Store, candidate: Candidate) -> None:
    store.write(store.directory / f"candidate-{candidate.id.hex}.json", candidate.model_dump_json())


def prepare(store: Store, docker_socket: Path, manifest_path: Path, profile: Profile, image: str, relay: str) -> Candidate:
    with manifest_path.open("rb") as file:
        document = file.read(MAX_MANIFEST_SIZE + 1)
    manifest = parse_manifest(document)
    try:
        with local_engine(docker_socket) as engine:
            proposal = engine.approve(manifest, profile, image, relay, None)
    except DOCKER_ERRORS as error:
        raise operation_error(error) from None
    candidate = Candidate(id=uuid4(), proposal=proposal, manifest_digest=f"sha256:{sha256(document).hexdigest()}")
    with store.lock("preparation"):
        save(store, candidate)
    return candidate


def require(store: Store, id: UUID) -> Candidate:
    candidate = store.get("candidate", id, Candidate)
    if candidate is None or candidate.id != id:
        raise AgentError(404, "This prepared package is unavailable.")
    return candidate


def list_candidates(store: Store, enabled: bool) -> Candidates:
    items = []
    if enabled:
        for path in sorted(store.directory.glob("candidate-*.json")):
            candidate = require(store, UUID(hex=path.stem.removeprefix("candidate-")))
            if candidate.approved_package_id is None:
                package = candidate.proposal
                items.append(CandidateSummary(id=candidate.id, name=package.manifest.app.name,
                                              version=package.manifest.app.version, architecture=package.architecture))
    return Candidates(enabled=enabled, items=items)


def approve(store: Store, docker_socket: Path, command: ApproveCandidate) -> PackageReview:
    with store.lock("preparation"):
        candidate = require(store, command.id)
        if candidate.review().review_token != command.review_token:
            raise AgentError(409, "The prepared package changed. Review the current manifest and image again.")
        package = candidate.proposal
        try:
            with local_engine(docker_socket) as engine:
                checked = engine.approve(package.manifest, package.profile, package.image_id, package.relay_image_id, None)
        except ManifestError as error:
            raise AgentError(422, str(error)) from None
        except DOCKER_ERRORS as error:
            raise operation_error(error) from None
        fields = {"id", "approved_at"}
        if package.model_dump(exclude=fields) != checked.model_dump(exclude=fields):
            raise AgentError(409, "The local image configuration changed. Prepare and review the package again.")
        approval = store.register(checked)
        candidate.approved_package_id = approval.id
        save(store, candidate)
        return review_package(approval)

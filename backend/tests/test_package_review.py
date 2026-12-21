from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.db.database import engine_for, session_factory
from app.main import create_app
from app.models import StudioRelease
from app.package_schemas import BuildArtifact, StagedImageRecord
from conftest import BASE_URL, add, sign_in, transition
from runtime_agent.manifest import parse_manifest
from runtime_agent.protocol import (
    ApproveCandidate, Availability, CandidateSummary, Candidates, CreatorBuild, InspectPackage, LocalAgent,
    PackageReview, Packages, Query,
)
from test_managed_api import APPS, add_account, approved_package, loopback_client
from test_studio_imports import COMMIT, REPOSITORY_URL
from test_studio_releases import PREPARED_MANIFEST, ZIP_DIGEST

PACKAGES = "/api/v1/admin/packages"


@pytest.fixture
def queued(settings, monkeypatch):
    local = settings.model_copy(update={"runtime_operator": "admin", "runtime_gui_approval": True})
    add_account(local, "package-creator", "user")
    state = SimpleNamespace(approve_calls=[], registered=False, after_approval=None)

    def build(app):
        document = PREPARED_MANIFEST.encode()
        stage = StagedImageRecord(image_id="sha256:" + "1" * 64, run_id=17, candidate_id=uuid4(), artifact=BuildArtifact(
            id=18, architecture="arm64", digest=ZIP_DIGEST,
        ))
        manifest_digest = "sha256:" + sha256(document).hexdigest()
        state.review = PackageReview(
            id=stage.candidate_id, manifest=parse_manifest(document), profile="local", architecture="arm64",
            image_id=stage.image_id, relay_image_id="sha256:" + "2" * 64, manifest_digest=manifest_digest,
            review_token="sha256:" + "3" * 64, creator_build=CreatorBuild(
                application_id=app["id"], repository_url=REPOSITORY_URL, commit=COMMIT, run_id=stage.run_id,
                artifact_id=stage.artifact.id, artifact_digest=stage.artifact.digest,
            ),
        )
        state.package = approved_package(catalog_slug=app["slug"], staged=True)
        state.path = f"{PACKAGES}/candidates/{stage.candidate_id}"
        engine = engine_for(local)
        try:
            with session_factory(engine)() as db:
                db.add(StudioRelease(application_id=app["id"], repository_url=REPOSITORY_URL, commit=COMMIT,
                                     profile="local", manifest_document=document, manifest_digest=manifest_digest,
                                     staged_image=stage.model_dump(mode="json")))
                db.commit()
        finally:
            engine.dispose()

    def agent(_self, command, _response, **_kwargs):
        if isinstance(command, Query):
            if command.operation == "candidates":
                item = CandidateSummary(
                    id=state.review.id, name="Desk Notes", version="1.2.0", architecture="arm64",
                    application_id=state.review.creator_build.application_id,
                    approved_package_id=state.package.id if state.registered else None,
                )
                return Candidates(enabled=True, items=[item])
            return Packages(availability=Availability(available=True), packages=[state.package] if state.registered else [])
        if isinstance(command, InspectPackage):
            assert command.operation == "inspect_candidate" and command.id == state.review.id
            return state.review
        assert isinstance(command, ApproveCandidate) and command.id == state.review.id
        state.approve_calls.append(command)
        state.registered = True
        if state.after_approval:
            state.after_approval()
        return state.review.model_copy(update={"id": state.package.id, "review_token": None})

    monkeypatch.setattr(LocalAgent, "call", agent)
    state.build = build
    state.settings = local
    return state


def test_creator_review_requires_opt_in_local_operator_admin_and_listing_scope(queued, listing):
    app = create_app(queued.settings)
    with loopback_client(app) as creator, loopback_client(app) as operator:
        sign_in(creator, "package-creator")
        draft = add(creator, listing)
        queued.build(draft)
        path = queued.path
        approval = {"confirmed": True, "review_token": queued.review.review_token}
        assert operator.get(path).status_code == 401
        sign_in(operator)
        assert operator.get(PACKAGES).json()["candidates"] == []
        assert operator.get(path).status_code == 404
        assert operator.post(path + "/approve", json=approval).status_code == 404
        assert queued.approve_calls == []

        transition(creator, draft, "submit")
        [candidate] = operator.get(PACKAGES).json()["candidates"]
        assert candidate["application"]["id"] == draft["id"] and not candidate["can_install"]
        assert operator.get(path).status_code == 200
        assert creator.get(path).status_code == 403
        assert operator.post(path + "/approve", json={**approval, "application_id": draft["id"]}).status_code == 422

        for settings, origin, peer, username in (
            (queued.settings, BASE_URL, "192.168.1.5", "admin"),
            (queued.settings, "http://localhost:5175", "127.0.0.1", "admin"),
            (queued.settings.model_copy(update={"runtime_gui_approval": False}), BASE_URL, "127.0.0.1", "admin"),
            (queued.settings.model_copy(update={"runtime_operator": "package-creator"}), BASE_URL, "127.0.0.1", "package-creator"),
        ):
            with loopback_client(create_app(settings), origin, peer) as denied:
                sign_in(denied, username)
                assert denied.post(path + "/approve", json=approval).status_code == 403
        assert queued.approve_calls == []


def test_approval_rechecks_stage_and_shields_a_package_until_association_commits(queued):
    with loopback_client(create_app(queued.settings)) as operator:
        sign_in(operator)
        draft = add(operator, {"name": "Desk Notes"})
        queued.build(draft)
        endpoint = queued.path + "/approve"
        approval = {"confirmed": True, "review_token": queued.review.review_token}
        assert operator.post(endpoint, json={**approval, "review_token": "sha256:" + "0" * 64}).status_code == 409
        assert queued.approve_calls == []

        def set_candidate(id):
            engine = engine_for(queued.settings)
            try:
                with session_factory(engine)() as db:
                    release = db.get(StudioRelease, draft["id"])
                    release.staged_image = {**release.staged_image, "candidate_id": str(id)}
                    db.commit()
            finally:
                engine.dispose()

        queued.after_approval = lambda: set_candidate(uuid4())
        failed = operator.post(endpoint, json=approval)
        assert failed.status_code == 409 and "creator build changed" in failed.text
        assert queued.registered and len(queued.approve_calls) == 1
        state = operator.get(PACKAGES).json()
        assert state["candidates"] == state["packages"] == []
        association = f"{PACKAGES}/{queued.package.id}/application"
        assert operator.put(association, json={"application_id": draft["id"], "confirmed": True}).status_code == 409
        assert operator.get(f"{APPS}/packages", params={"application_id": draft["id"]}).json()["packages"] == []
        install = {"package_id": str(queued.package.id), "application_id": draft["id"], "install_key": str(uuid4())}
        assert operator.post(f"{APPS}/install", json=install).status_code == 404

        set_candidate(queued.review.id)
        queued.after_approval = None
        assert len(operator.get(PACKAGES).json()["candidates"]) == 1
        done = operator.post(endpoint, json=approval)
        assert done.status_code == 200 and done.json()["id"] == str(queued.package.id)
        state = operator.get(PACKAGES).json()
        assert state["candidates"] == []
        assert state["packages"][0]["application"]["id"] == draft["id"]

from pathlib import Path

import pytest
import yaml

from runtime_agent.manifest import ManifestError, load_manifest, parse_manifest
from test_studio_imports import VALID_MANIFEST

FIXTURE = Path(__file__).parent / "fixtures" / "inventory-v03.yaml"
GENERIC_DOCUMENT = (FIXTURE.parent / "counter-journal" / "vibehub.yaml").read_text()


@pytest.mark.parametrize(("document", "app_id", "port", "health", "path", "authentication"), [
    (GENERIC_DOCUMENT, "org.example.counter-journal", 7419, "/readyz", "/var/journal/entries", "none"),
    (VALID_MANIFEST, "org.example.desk-notes", 8080, "/health", "/data/notes", "standalone"),
])
def test_unrelated_applications_follow_the_same_contract(document, app_id, port, health, path, authentication):
    manifest = parse_manifest(document)
    assert (manifest.app.id, manifest.http.internal_port, manifest.http.health_path) == (app_id, port, health)
    assert manifest.storage[0].path == path
    assert manifest.local_authentication("local") == authentication
    manifest.check_local_configuration()
    with pytest.raises(ManifestError, match="reviewed Inventory"):
        manifest.local_authentication("inventory-v03")


@pytest.mark.parametrize("field", ["spec_version", "app.id", "app.version", "package.architectures", "http.health_path",
                                  "network.egress", "authentication.mode", "capabilities"])
def test_generic_missing_required_field(field):
    document = yaml.safe_load(GENERIC_DOCUMENT)
    section, _, key = field.partition(".")
    if key:
        del document[section][key]
    else:
        del document[section]
    with pytest.raises(ManifestError, match=field.replace(".", r"\.")):
        parse_manifest(yaml.safe_dump(document))


@pytest.mark.parametrize(("old", "new"), [("ingress: loopback", "ingress: instance_gateway"), ("egress: deny", "egress: allow")])
def test_generic_manifest_cannot_opt_into_unsupported_networking(old, new):
    manifest = parse_manifest(GENERIC_DOCUMENT.replace(old, new))
    with pytest.raises(ManifestError, match="loopback ingress and denied egress"):
        manifest.local_authentication("local")


def test_generic_invalid_authentication_is_rejected():
    with pytest.raises(ManifestError, match=r"authentication\.mode"):
        parse_manifest(GENERIC_DOCUMENT.replace("mode: none", "mode: vibehub"))


def test_inventory_contract_and_reviewed_local_profile():
    manifest = load_manifest(FIXTURE)
    assert manifest.app.id == "local.hiepqvbn.inventory"
    assert manifest.app.version == "1.2.0"
    assert manifest.package.architectures == ["arm64"]
    assert (manifest.http.internal_port, manifest.http.health_path) == (8787, "/api/health")
    assert manifest.storage[0].path == "/data"
    assert manifest.local_authentication("inventory-v03") == "none"
    with pytest.raises(ManifestError, match="loopback"):
        manifest.local_authentication("local")


@pytest.mark.parametrize(("before", "after", "error"), [
    ('"0.1"', '"0.2"', "spec_version"),
    ('"1.2.0"', '"beta"', "app.version"),
    ("local.hiepqvbn.inventory", "invalid slug", "app.id"),
    ("arm64", "riscv64", "package.architectures"),
    ("internal_port: 8787", "internal_port: 65536", "http.internal_port"),
    ("/api/health", "//example.org", "http.health_path"),
    ("/api/health", "/api/../status", "http.health_path"),
    ("path: /data", "path: /run/docker.sock", "storage.0.path"),
    ("config_key: INVENTORY_DATA_DIR", "config_key: UNKNOWN", "storage configuration"),
    ("mode: standalone", "mode: gateway", "authentication.mode"),
    ("health, backup, upgrade", "health, root", "capabilities"),
    ("egress: deny", "egress: anything", "network.egress"),
    ("dockerfile: Dockerfile", "dockerfile: ../Dockerfile", "package.build.dockerfile"),
    ("internal_port: 8787", "internal_port: 8787\n  internal_port: 80", "YAML manifest"),
    ("name: Inventory", "name: !!python/name:os.system", "YAML manifest"),
    ("name: Inventory", "name: *alias", "YAML manifest"),
])
def test_invalid_manifest_fields(tmp_path, before, after, error):
    path = tmp_path / "manifest.yaml"
    path.write_text(FIXTURE.read_text().replace(before, after, 1))
    with pytest.raises(ManifestError, match=error):
        load_manifest(path)


def test_inventory_profile_uses_exact_reviewed_runtime_contract(tmp_path):
    path = tmp_path / "manifest.yaml"
    path.write_text(FIXTURE.read_text().replace("internal_port: 8787", "internal_port: 8780"))
    with pytest.raises(ManifestError, match="only to the reviewed"):
        load_manifest(path).local_authentication("inventory-v03")


def test_native_loopback_contract_accepts_no_auth_without_inventory_profile(tmp_path):
    path = tmp_path / "manifest.yaml"
    path.write_text(
        FIXTURE.read_text().replace("local.hiepqvbn.inventory", "org.example.notebook")
        .replace("instance_gateway", "loopback").replace("mode: standalone", "mode: none")
    )
    assert load_manifest(path).local_authentication("local") == "none"

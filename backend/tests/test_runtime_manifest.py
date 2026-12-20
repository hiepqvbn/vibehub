from pathlib import Path

import pytest

from runtime_agent.manifest import ManifestError, load_manifest

FIXTURE = Path(__file__).parent / "fixtures" / "inventory-v03.yaml"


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

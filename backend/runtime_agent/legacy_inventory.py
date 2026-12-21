"""The explicit approval exception for the reviewed Inventory 1.2.0 draft."""

from typing import Literal

from .manifest import HTTP, Manifest, ManifestError, Network, Storage


def reviewed_authentication(manifest: Manifest) -> Literal["none"]:
    if (
        (manifest.app.id, manifest.app.version, manifest.package.architectures) !=
        ("local.hiepqvbn.inventory", "1.2.0", ["arm64"])
        or manifest.http != HTTP(internal_port=8787, health_path="/api/health")
        or manifest.storage != [Storage(name="app-data", path="/data", config_key="INVENTORY_DATA_DIR")]
        or manifest.network != Network(ingress="instance_gateway", egress="deny")
        or manifest.authentication.mode != "standalone"
        or {variable.key for variable in manifest.configuration} != {
            "INVENTORY_DATA_DIR", "INVENTORY_DB_PATH", "INVENTORY_HOST", "INVENTORY_PORT",
        }
        or any(variable.required or variable.secret for variable in manifest.configuration)
    ):
        raise ManifestError("The Inventory v0.3 profile applies only to the reviewed Inventory 1.2.0 draft contract.")
    return "none"


def check_image_user(user: str) -> None:
    if user != "10001:10001":
        raise ManifestError("The reviewed Inventory profile requires UID and GID 10001.")

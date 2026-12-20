import argparse
from pathlib import Path

from pydantic import ValidationError

from app.core.config import Settings

from .manifest import ManifestError, load_manifest
from .protocol import AgentError, Availability, LocalAgent, Query


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage VibeHub’s trusted local runtime.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve")
    commands.add_parser("status")
    validate = commands.add_parser("validate-manifest")
    validate.add_argument("manifest", type=Path)
    validate.add_argument("--profile", choices=("inventory-v03", "local"))
    approve = commands.add_parser("approve-package")
    approve.add_argument("manifest", type=Path)
    approve.add_argument("--image", required=True)
    approve.add_argument("--relay-base", required=True)
    approve.add_argument("--profile", choices=("inventory-v03", "local"), default="local")
    approve.add_argument("--catalog-slug")
    approve.add_argument("--approve", required=True, action="store_true")
    args = parser.parse_args()

    try:
        if args.command == "validate-manifest":
            manifest = load_manifest(args.manifest)
            if args.profile:
                manifest.local_authentication(args.profile)
            print(f"Valid spec {manifest.spec_version} · {manifest.app.id} {manifest.app.version}")
            return
        settings = Settings()
        if args.command == "status":
            status = LocalAgent(settings.runtime_directory).call(Query(operation="status"), Availability)
            if not status.available:
                raise AgentError(503, status.reason or "Docker Desktop is unavailable.")
            print(f"Local runtime available · Linux {status.architecture}")
            return
        if settings.profile != "local":
            raise AgentError(403, "Use the local catalog profile for the managed runtime.")

        from .docker_host import DOCKER_ERRORS, local_engine, operation_error
        from .store import Store

        store = Store(settings.runtime_directory)
        if args.command == "approve-package":
            manifest = load_manifest(args.manifest)
            try:
                with local_engine(settings.runtime_docker_socket) as engine:
                    approval = engine.approve(manifest, args.profile, args.image, args.relay_base, args.catalog_slug)
            except DOCKER_ERRORS as error:
                raise operation_error(error) from None
            package = store.register(approval)
            print(f"Approved {manifest.app.name} {manifest.app.version} ({package.id})")
            print(f"Application image {package.image_id}\nRelay base {package.relay_image_id}")
            return

        from .runtime import Runtime
        from .server import serve

        with store.lock("agent"):
            namespace, token = store.identity()
            serve(Runtime(
                store, namespace, settings.runtime_docker_socket,
                range(settings.runtime_port_start, settings.runtime_port_end + 1),
                {settings.frontend_port, settings.backend_port},
            ), token)
    except KeyboardInterrupt:
        return
    except (AgentError, ManifestError, OSError, ValidationError) as error:
        detail = str(error) if not isinstance(error, ValidationError) else (
            "Check the local runtime configuration and catalog slug."
        )
        parser.exit(1, f"{detail}\n")


if __name__ == "__main__":
    main()

from app.source_schemas import CompatibilityCheck, CompatibilityReport, CompatibilityStatus, ManifestSummary
from runtime_agent.manifest import Manifest, ManifestError, Profile, parse_manifest


def verification_checks() -> list[CompatibilityCheck]:
    return [
        CompatibilityCheck(key="approval", group="verification", label="Package approval", status="unverified",
                           detail="An operator must approve the exact image before this build can be installed.",
                           blocks="installation"),
        CompatibilityCheck(key="image", group="verification", label="Image verification", status="unverified",
                           detail="Review the local image for Linux architecture, user, port and storage defaults."),
        CompatibilityCheck(key="install", group="verification", label="Installation verification", status="unverified",
                           detail="Install a disposable copy and open it on the Mac."),
        CompatibilityCheck(key="health", group="verification", label="Health verification", status="unverified",
                           detail="Confirm the installed app returns HTTP 2xx on its readiness path."),
        CompatibilityCheck(key="persistence", group="verification", label="Storage persistence", status="unverified",
                           detail="Write test data and check it after a restart. Use a second copy to check isolation."),
    ]


def incomplete_report(profile: Profile, status: CompatibilityStatus, check: CompatibilityCheck) -> CompatibilityReport:
    return CompatibilityReport(profile=profile, status=status, checks=[
        check,
        CompatibilityCheck(group="build", label="Build readiness", status="unverified",
                           detail="Check the build recipe and workflow after the manifest can be read."),
        CompatibilityCheck(group="runtime", label="Runtime requirements", status="unverified",
                           detail="The manifest is needed to check local runtime requirements."),
        *verification_checks(),
    ])


def inspect_manifest(document: str | bytes, profile: Profile) -> tuple[CompatibilityReport, Manifest | None]:
    try:
        manifest = parse_manifest(document)
    except ManifestError as error:
        return incomplete_report(profile, "needs_attention", CompatibilityCheck(
            key="manifest", label="Manifest validity", status="needs_attention", detail=str(error),
            why="VibeHub uses these fields to review, build and start an app.",
            action="Correct the listed fields in the root vibehub.yaml using manifest specification 0.1.",
            blocks="installation",
        )), None

    runtime_authentication = None
    try:
        runtime_authentication = manifest.local_authentication(profile)
    except ManifestError as error:
        policy = CompatibilityCheck(
            group="runtime", label="Network and profile", status="unsupported", detail=str(error),
            why="Managed apps open only on this Mac and run without outbound network access.",
            action="Use the local profile with loopback ingress and denied egress if the app can operate within those limits.",
            blocks="installation",
        )
    else:
        policy = CompatibilityCheck(
            group="runtime", label="Network policy", status="passed",
            detail="The local runtime uses loopback ingress and denied egress." if profile == "local" else
            "The reviewed Inventory exception runs on the same loopback and isolated network policy.",
        )

    try:
        manifest.check_local_configuration()
    except ManifestError as error:
        configuration = CompatibilityCheck(
            group="runtime", label="Required secrets", status="unsupported", detail=str(error),
            why="VibeHub cannot inject per-installation credentials or settings.",
            action="Make local operation possible without injected secrets, or share the app for self-hosting. Keep secrets out of images.",
            blocks="installation",
        )
    else:
        needs_defaults = any(variable.required for variable in manifest.configuration) or any(
            mount.config_key for mount in manifest.storage
        )
        configuration = CompatibilityCheck(
            group="runtime", label="Configuration", status="unverified" if needs_defaults else "passed",
            detail="The image must supply required non-secret defaults and map each storage key to its declared path."
            if needs_defaults else "The manifest needs no required defaults or storage variables.",
        )

    if runtime_authentication is None:
        authentication = "Review the manifest profile before interpreting the app’s sign-in declaration."
    elif runtime_authentication != manifest.authentication.mode:
        authentication = "The reviewed Inventory release has no app login. The legacy declaration is kept for compatibility."
    elif manifest.authentication.mode == "standalone":
        authentication = "The app declares its own sign-in. Verify the actual sign-in flow in a disposable copy."
    else:
        authentication = "The app declares no sign-in. Other processes on the Mac can reach its loopback address."

    app = manifest.app
    return CompatibilityReport(
        profile=profile,
        status="needs_attention" if policy.blocks or configuration.blocks else "ready_for_review",
        manifest=ManifestSummary(
            spec_version=manifest.spec_version, application_id=app.id, version=app.version,
            artifact="image" if manifest.package.image else "recipe", architectures=manifest.package.architectures,
            internal_port=manifest.http.internal_port, health_path=manifest.http.health_path,
            storage_paths=[volume.path for volume in manifest.storage], ingress=manifest.network.ingress,
            egress=manifest.network.egress, declared_authentication=manifest.authentication.mode,
            runtime_authentication=runtime_authentication,
        ),
        checks=[
            CompatibilityCheck(key="manifest", label="Manifest validity", status="passed",
                               detail=f"Valid VibeHub manifest specification {manifest.spec_version}."),
            CompatibilityCheck(label="Application identity", status="passed", detail=app.id),
            CompatibilityCheck(label="Application version", status="passed", detail=app.version),
            CompatibilityCheck(group="build", label="Package architectures", status="passed",
                               detail=f"Declared Linux architectures: {', '.join(manifest.package.architectures)}. "
                               "An image must match the local Docker engine."),
            CompatibilityCheck(group="runtime", label="HTTP port", status="passed",
                               detail=f"The app declares internal TCP port {manifest.http.internal_port}."),
            CompatibilityCheck(group="runtime", label="Health check", status="passed",
                               detail=f"The app declares HTTP readiness at {manifest.http.health_path}."),
            CompatibilityCheck(group="runtime", label="Persistent storage", status="passed",
                               detail=", ".join(volume.path for volume in manifest.storage) or "No persistent mounts declared."),
            configuration, policy,
            CompatibilityCheck(group="runtime", label="Authentication",
                               status="passed" if runtime_authentication is not None else "unverified",
                               detail=authentication),
            CompatibilityCheck(group="runtime", label="Runtime permissions", status="unverified",
                               detail="Check for a numeric non-root user and group, writable mounts and a read-only root filesystem."),
            *verification_checks(),
        ],
    ), manifest

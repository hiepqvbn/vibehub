from app.core.errors import Problem
from app.import_schemas import CompatibilityCheck, CompatibilityReport, ImportPreview, ManifestSummary
from app.schemas import AppInput, Links
from app.services import github
from runtime_agent.manifest import Manifest, ManifestError, Profile, parse_manifest


def inspect_manifest(document: str | bytes, profile: Profile) -> tuple[CompatibilityReport, Manifest | None]:
    try:
        manifest = parse_manifest(document)
    except ManifestError as error:
        return CompatibilityReport(profile=profile, status="needs_attention", checks=[
            CompatibilityCheck(label="Manifest validation", status="needs_attention", detail=str(error)),
        ]), None

    checks = [CompatibilityCheck(
        label="Manifest validation", status="passed", detail=f"Valid VibeHub manifest version {manifest.spec_version}.",
    )]
    runtime_authentication = None
    try:
        runtime_authentication = manifest.local_authentication(profile)
    except ManifestError as error:
        checks.append(CompatibilityCheck(label="Runtime profile", status="needs_attention", detail=str(error)))
    else:
        checks.append(CompatibilityCheck(
            label="Runtime profile", status="passed",
            detail="The declared ingress, egress, and authentication satisfy this manifest profile.",
        ))
    if any(variable.secret and variable.required for variable in manifest.configuration):
        checks.append(CompatibilityCheck(
            label="Required secrets", status="needs_attention",
            detail="The local runtime cannot supply required secret variables. Review how the app obtains them.",
        ))
    elif any(variable.required for variable in manifest.configuration):
        checks.append(CompatibilityCheck(
            label="Required configuration", status="unverified",
            detail="Required variables need usable non-secret defaults in the reviewed image.",
        ))
    checks.extend([
        CompatibilityCheck(label="Package image", status="unverified",
                           detail="Review a local image for engine architecture, non-root user, port, and storage defaults."),
        CompatibilityCheck(label="Managed installation", status="unverified",
                           detail="Verify readiness and storage persistence on a disposable installation after image approval."),
    ])
    return CompatibilityReport(
        profile=profile, status="needs_attention" if any(check.status == "needs_attention" for check in checks) else "ready_for_review",
        manifest=ManifestSummary(
            spec_version=manifest.spec_version, application_id=manifest.app.id, version=manifest.app.version,
            artifact="image" if manifest.package.image else "recipe", architectures=manifest.package.architectures,
            internal_port=manifest.http.internal_port, health_path=manifest.http.health_path,
            storage_paths=[volume.path for volume in manifest.storage], ingress=manifest.network.ingress,
            egress=manifest.network.egress, declared_authentication=manifest.authentication.mode,
            runtime_authentication=runtime_authentication,
        ), checks=checks,
    ), manifest


def local_preview(document: str, profile: Profile) -> ImportPreview:
    report, manifest = inspect_manifest(document, profile)
    draft = None
    if manifest is not None:
        description = manifest.app.description or ""
        draft = AppInput(
            name=manifest.app.name, short_description=description[:180], description=description,
            version=manifest.app.version, license=manifest.app.license or "",
        )
    return ImportPreview(draft=draft, report=report)


def github_preview(ref: github.RepositoryRef, profile: Profile) -> ImportPreview:
    source = github.repository(ref)
    manifest = None
    release = None
    notices = []
    can_check_release = True
    try:
        document = github.manifest_document(source.ref)
    except Problem as error:
        can_check_release = error.status not in {429, 503}
        report = CompatibilityReport(profile=profile, status="unavailable", checks=[
            CompatibilityCheck(label="Repository manifest", status="unverified", detail=error.detail),
        ])
    else:
        if document is None:
            report = CompatibilityReport(profile=profile, status="missing", checks=[
                CompatibilityCheck(label="Repository manifest", status="unverified",
                                   detail="The default branch has no root vibehub.yaml to inspect."),
            ])
        else:
            report, manifest = inspect_manifest(document, profile)

    if can_check_release:
        try:
            release = github.latest_release(source.ref)
        except Problem as error:
            notices.append(error.detail)
        else:
            if release is None:
                notices.append("GitHub returned no usable full release for the draft download link.")

    application = manifest.app if manifest is not None else None
    description = source.description or (application.description if application else None) or ""
    return ImportPreview(
        draft=AppInput(
            name=application.name if application else source.name, short_description=description[:180], description=description,
            license=source.license or (application.license if application else None) or "",
            version=(release.version if release else "") or (application.version if application else ""),
            links=Links(repository=source.ref.url, download=release.url if release else None), tags=source.topics,
        ),
        homepage=source.homepage, report=report, notices=notices,
    )

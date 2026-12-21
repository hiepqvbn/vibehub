from app.core.errors import Problem
from app.package_schemas import BuildProgress
from app.services import github
from app.source_schemas import CompatibilityCheck
from runtime_agent.manifest import Architecture, Build


def inspect_files(ref: github.RepositoryRef, commit: str, recipe: Build | None) -> list[CompatibilityCheck]:
    if recipe is None:
        return [CompatibilityCheck(
            group="build", label="GitHub build recipe", status="missing",
            detail="The manifest provides an image reference instead of a build recipe.",
            why="The creator workflow builds an image from the inspected commit.",
            action="For GitHub builds, replace package.image with package.build and provide a Dockerfile and build context.",
            blocks="creator_build",
        )]

    files = [
        ("Dockerfile", recipe.dockerfile, "file", "Docker needs this file to assemble the application image.",
         "Add the Dockerfile at the declared path or correct package.build.dockerfile."),
        ("Build context", recipe.context, "directory", "Docker needs this directory for files used by the recipe.",
         "Choose an existing repository directory in package.build.context. Use . for the repository root."),
        ("GitHub Actions workflow", github.WORKFLOW_PATH, "file", "GitHub needs the workflow to build a ZIP for this commit.",
         "Copy the VibeHub creator workflow template to .github/workflows/vibehub-package.yml."),
    ]
    checks = []
    upstream_issue = None
    for label, path, kind, why, action in files:
        actual = None
        if upstream_issue is None:
            try:
                actual = "directory" if kind == "directory" and path == "." else github.content_kind(ref, path, commit)
            except Problem as error:
                upstream_issue = error.detail
        if upstream_issue is not None:
            checks.append(CompatibilityCheck(group="build", label=label, status="unverified", detail=upstream_issue,
                                             why=why, action="Recheck compatibility when GitHub is available.",
                                             blocks="creator_build"))
        elif actual == kind:
            checks.append(CompatibilityCheck(group="build", label=label, status="passed",
                                             detail=f"Found {path} at the inspected commit."))
        else:
            detail = f"{path} is missing at the inspected commit." if actual is None else f"{path} must be a {kind}."
            checks.append(CompatibilityCheck(group="build", label=label,
                                             status="missing" if actual is None else "needs_attention",
                                             detail=detail, why=why, action=action, blocks="creator_build"))
    return checks


def artifacts_check(build: BuildProgress, architectures: list[Architecture]) -> CompatibilityCheck:
    status = "unverified"
    why = "The operator needs a ZIP for the local Docker engine before image review."
    action = "Push the integration or run the workflow on the inspected commit. Check the build again after it finishes."
    detail = "GitHub has no matching workflow run for this commit yet."
    blocks = "creator_build"
    if build.status in {"queued", "running"}:
        detail = "GitHub Actions is preparing this commit."
        action = "Wait for the run to finish and recheck the build."
    elif build.status == "failed":
        status = "needs_attention"
        detail = "The GitHub Actions run did not succeed."
        action = "Open the run and inspect the failed job’s log. Fix the build and recheck the resulting commit."
    elif build.status == "artifact_missing":
        status = "missing"
        detail = "The run finished without a usable ZIP for any declared architecture."
        action = "Check artifact upload, expiry and names. Use vibehub-arm64 or vibehub-amd64 for the matching job."
    elif build.status == "artifact_ready":
        available = {item.architecture for item in build.artifacts}
        detail = f"GitHub lists a ZIP for Linux {', '.join(sorted(available))}."
        missing = sorted(set(architectures) - available)
        status = "needs_attention" if missing else "passed"
        blocks = None
        if missing:
            why = "An operator can stage a ZIP only on its matching architecture."
            action = f"Check artifact upload and expiry for Linux {', '.join(missing)}."
        else:
            why = action = None
    return CompatibilityCheck(key="artifacts", group="build", label="Package artifacts", status=status, detail=detail,
                              why=why, action=action, blocks=blocks)

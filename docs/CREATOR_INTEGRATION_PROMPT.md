# Creator integration prompt

Open **Studio → Import application → Creator integration prompt** to copy a
prompt into a coding agent in your app repository. Supply the
[VibeHub App Specification](VIBEHUB_APP_SPEC.md) and any compatibility report
you copied from Studio. The Studio prompt highlights the selected profile
and checks that need attention.

For an app with no manifest yet, use this prompt.

> Review this standalone application for the optional VibeHub App Specification.
> Read the supplied `VIBEHUB_APP_SPEC.md`, inspect the repository, and identify
> which compatibility level is feasible. Preserve the existing standalone start,
> login, and data flows. Describe compatibility gaps and propose the smallest
> changes before editing.
>
> Add a versioned `vibehub.yaml` with tested architectures, application version,
> public source and license information, HTTP configuration, persistent storage,
> settings, resource estimates, network needs, and authentication mode. Make the
> app's listen port and storage location configurable. Keep source and runtime
> data in separate paths. Document settings and secret references using
> fictional examples. Exclude real credentials, exports, and personal databases
> from Git, container build inputs, and distribution.
>
> Add a lightweight health endpoint that reports readiness without exposing
> sensitive details. Target loopback ingress and denied egress for the native
> local profile. Prepare a reproducible container recipe where appropriate,
> expose the readiness port, and run as a numeric non-root user and group.
> Document how to start the app standalone, configure one isolated instance,
> back up its data, and upgrade or restore it. Verify data survives restart and
> an upgrade using disposable fixtures. Report the achieved compatibility level,
> supported architectures, configuration and storage requirements, verifications,
> and remaining gaps.

When a Studio report already exists, ask your coding agent to explain each
finding and propose the smallest change that preserves standalone behavior.
After editing, inspect the revised manifest again and verify the reviewed
image and its data lifecycle separately. [Package approval](PACKAGE_APPROVAL.md)

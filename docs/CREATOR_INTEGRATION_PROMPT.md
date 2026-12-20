# Creator integration prompt

Use this prompt with a coding agent in an application repository when you
choose to evaluate future VibeHub packaging.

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
> sensitive details. Prepare a reproducible container recipe where appropriate.
> Document how to start the app standalone, configure one isolated instance,
> back up its data, and upgrade or restore it. Verify data survives restart and
> an upgrade using disposable fixtures. Report the achieved compatibility level,
> supported architectures, configuration and storage requirements, verifications,
> and remaining gaps.

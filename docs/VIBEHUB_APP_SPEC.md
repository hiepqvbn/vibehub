# VibeHub App Specification proposal

This optional proposal describes how standalone applications could declare
compatibility with a future VibeHub runtime. VibeHub v0.2 supports listing and
connecting apps. The manifest below is an illustrative contract for later
packages.

| Level | Compatibility | Requirements |
| --- | --- | --- |
| 0 | Listed | Public catalog metadata and source or release links |
| 1 | Connectable | An existing HTTP(S) app can be registered and opened |
| 2 | Packageable | A reviewed container image or build recipe and a versioned manifest |
| 3 | Managed | Tested installation, lifecycle, persistent storage, access control, and upgrades through a managed runtime |

## Proposed `vibehub.yaml`

```yaml
spec_version: "0.1"
app:
  id: org.example.notebook
  name: Example Notebook
  version: "1.0.0"
  description: A simple standalone notes app
  license: MIT
  repository: https://example.org/source
package:
  architectures: [arm64, amd64]
  image: registry.example.org/notebook:1.0.0
  # Alternatively, reference a reviewed build context and Dockerfile.
  # build: {context: ".", dockerfile: "Dockerfile"}
http:
  internal_port: 8080
  health_path: /health
storage:
  - name: app-data
    path: /var/lib/notebook
    config_key: NOTEBOOK_DATA_DIR
configuration:
  - key: NOTEBOOK_DATA_DIR
    required: true
    secret: false
  - key: APP_SETUP_SECRET
    required: true
    secret: true
resources:
  memory_mib: 256
  cpu_cores: 0.5
network:
  ingress: instance_gateway
  egress: deny
authentication:
  mode: standalone
capabilities: [health, backup, upgrade]
upgrade:
  instructions: docs/upgrades.md
  database_migration: on_start
  backup_required: true
```

Evaluate manifest and application versions separately. A future runtime should
reject unsupported manifest versions and validate IDs, capabilities, and
permissions before any operation. Allow creators to choose their language
and framework. An app should start and run independently using documented
configuration and support only the architectures it has tested.

## Isolation and lifecycle

Plan for one application's user per instance, with a dedicated database or
data directory and isolated credentials. Store deployment artifacts
separately from writable data. A version update should keep the same
persistent volume, follow an explicit schema upgrade path, and support
restore from a tested backup. Document the expected traffic, memory, CPU,
and network access. Keep secrets as runtime references and keep their values
out of the manifest.

Future `managed_container`, `remote_agent`, and `browser_local` runtimes
may declare different capabilities. Provisioning, health, start, stop,
update, rollback, and removal should live behind a scoped runtime boundary.
Any host-side agent needs explicit package approval, constrained execution,
and separate instance storage. A future platform authentication mode needs
a trust design for gateways and applications that still support standalone
operation. Isolation from other application users and privacy from an
infrastructure operator are separate requirements.

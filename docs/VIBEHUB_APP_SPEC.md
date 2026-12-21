# VibeHub App Specification

Manifest version **0.1** defines the local package contract for v0.4a.
Applications serve a single HTTP origin at the root and keep persistent data
inside the directories they declare. VibeHub validates manifests. The
operator approves exact local images in the terminal or through the optional
prepared-candidate workflow in Admin Console.

| Level | Compatibility | Requirements |
| --- | --- | --- |
| 0 | Listed | Reviewed catalog metadata and distribution links |
| 1 | Connectable | A running HTTP(S) origin that My Apps can open |
| 2 | Packageable | A reviewed container artifact or recipe and versioned manifest |
| 3 | Managed | Verified installation, readiness, lifecycle, and persistent storage in the stated runtime and access model |

Inventory v0.3 proved Level 2 on ARM64. VibeHub v0.4a tests its managed
lifecycle through the loopback runtime. Authenticated access and automated
upgrades are later milestones.

## Fields

| Field | Required | Meaning |
| --- | --- | --- |
| `spec_version` | Yes | Quoted string `"0.1"` |
| `app.id`, `app.name`, `app.version` | Yes | Reverse-DNS identifier with at least three lowercase segments, display name, and version such as `1.2.0` |
| `app.description`, `app.license`, `app.repository` | No | Plain-text metadata and optional HTTP(S) repository URL |
| `package.architectures` | Yes | Unique values from `arm64` and `amd64`. The engine, image, and declaration must agree |
| `package.image` or `package.build` | One | Image hint or relative `context` and `dockerfile` paths for review |
| `http.internal_port`, `http.health_path` | Yes | TCP port and literal origin-relative readiness path. The runtime expects HTTP 2xx |
| `storage` | No | Up to eight unique mounts with `name`, an absolute data `path`, and optional `config_key` |
| `configuration` | No | Unique environment `key` declarations. `required` and `secret` default to false |
| `network.ingress`, `network.egress` | Yes | Local packages require `loopback` and `deny`. The schema also recognizes draft `instance_gateway` ingress and `allow` egress for review |
| `authentication.mode` | Yes | `none` for apps without sign-in or `standalone` for app-managed sign-in |
| `capabilities` | Yes | Include `health`. `backup` and `upgrade` describe application capabilities |
| `resources`, `upgrade` | No | Resource estimates and relative upgrade documentation. The runtime uses fixed limits and treats these as review metadata |

For example, a local package for a notebook might declare this contract.

```yaml
spec_version: "0.1"
app:
  id: org.example.notebook
  name: Notebook
  version: "1.0.0"
package:
  architectures: [arm64, amd64]
  image: notebook:1.0.0
http:
  internal_port: 8080
  health_path: /health
storage:
  - name: notes
    path: /data
    config_key: NOTEBOOK_DATA_DIR
configuration:
  - key: NOTEBOOK_DATA_DIR
    required: true
network:
  ingress: loopback
  egress: deny
authentication:
  mode: none
capabilities: [health]
```

The validator rejects unknown fields, duplicate keys, YAML aliases, malformed
paths, and unsupported versions. Storage paths must be disjoint and avoid
system directories. A mount's configuration key must be declared, non-secret,
and set to that path by the reviewed image. Required variables must have usable
non-secret image defaults for v0.4a. The image must declare a numeric non-root
UID and GID and expose the specified TCP port.

## Studio compatibility reports

Studio inspects pasted or uploaded manifests and a public repository's root
`vibehub.yaml` using the terminal validator. The report shows declared
architectures, HTTP readiness, storage, network, and authentication.
**Manifest ready for review** means the parsed declarations satisfy the
selected profile and its static configuration checks. To reach Level 2,
review a matching image or recipe. To establish Level 3, exercise an
approved package and verify readiness, lifecycle, and independent storage
using disposable data. [Studio import](STUDIO.md) · [Package approval](PACKAGE_APPROVAL.md)

GitHub inspection records the repository and commit used to read the
manifest. The release tag, manifest app version, catalog version, and
immutable image ID are independent fields. Source inspection and local image
approval alone establish no link between a commit and an image. The
creator artifact workflow can record evidence for its specific pinned build.
[Application identity](APP_IDENTITY.md)

## Inventory's reviewed profile

The draft Inventory manifest describes gateway ingress and uses
`standalone` from the v0.3 integration. The explicit `inventory-v03` profile
accepts the reviewed Inventory 1.2.0 ARM64 contract with TCP 8787,
`/api/health`, `/data`, and UID/GID 10001. It declares that Inventory has
no login and implements loopback ingress with an isolated app bridge. The
same draft manifest can be validated on its own.
[Package approval](PACKAGE_APPROVAL.md)

Repository URLs, license metadata, and resource measurements are optional
for private local testing. Public distribution or commercial hosting
requires explicit usage rights. Package metadata is descriptive. Runtime
approval pins a separate local image ID, and the agent starts that exact
image using its reviewed defaults.

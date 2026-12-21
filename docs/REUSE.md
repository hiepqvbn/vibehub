# Reuse assessment

The VibeHub workspace was empty at kickoff. Inventory, Babylog, and Asset
Management had no source files inside this workspace available for review. The
first three records use the descriptions supplied in the project brief.

| Candidate | License and fit | Decision |
| --- | --- | --- |
| [Full Stack FastAPI Template](https://github.com/fastapi/full-stack-fastapi-template) | [MIT](https://github.com/fastapi/full-stack-fastapi-template/blob/master/LICENSE). Maintained, with FastAPI, React, Vite and tests. Its SQLModel, PostgreSQL, Docker Compose, mail and deployment components add more dependencies and setup than a local, SQLite-first catalog needs. | Use the framework packages directly. |
| [Awwesome](https://github.com/mkitzmann/awwesome) | BSD-3-Clause code, CC BY-SA 3.0 upstream data. SQLite and good catalog filters. Uses SvelteKit, Drizzle, a catalog submodule and separate GitHub metadata tooling. | Reference for faceted discovery and recent listings. Reimplementing the curated publishing flow there would also change both stacks. |
| [Awesome Selfhosted data](https://github.com/awesome-selfhosted/awesome-selfhosted-data) | CC BY-SA 3.0 data. Maintained metadata with tags, licenses, and source links. It is a dataset with build tooling and would fill a curated catalog before its creators opted in. | Reference for link and license fields. |
| [F-Droid server](https://github.com/f-droid/fdroidserver) | GPL-3.0-or-later. Maintained Android-specific build and publishing tools, with APK verification and repository dependencies. | Use the [metadata reference](https://f-droid.org/docs/Build_Metadata_Reference/) for field ideas. Android builds are outside the catalog's scope. |
| [Umbrel App Store](https://github.com/getumbrel/umbrel-apps) | App manifest repository tied to container installation. The [Umbrel platform](https://github.com/getumbrel/umbrel/blob/master/LICENSE.md) uses PolyForm Noncommercial 1.0.0. Individual apps have their own terms. | Reference for curation and clear compatibility information. |
| [CasaOS AppStore](https://github.com/IceWhaleTech/CasaOS-AppStore) | Apache-2.0 store manifests. The format and workflows depend on Compose and the CasaOS/ZimaOS runtime. | Reference for structured metadata. |

[GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
provides the distribution model. [PikaPods](https://www.pikapods.com/apps) groups
apps around practical uses and links to upstream projects. [AlternativeTo](https://alternativeto.net/faq/)
makes platform compatibility easy to scan. [Product Hunt](https://www.producthunt.com/)
makes recent entries easy to find. [vibe-hub.ai](https://vibe-hub.ai/) and
[vibehub.build](https://vibehub.build/) provide examples of community submission
and discovery flows. VibeHub's entry point is the everyday problem a visitor wants
to solve.

## Implementation choice

Use React, TypeScript, Vite, Tailwind, React Router and Lucide with a FastAPI,
SQLAlchemy and Alembic modular monolith. A single SQLite file holds the catalog,
staff accounts and sessions. The UI and API share an origin through the Vite
proxy. A separate SQLite file holds explicitly seeded demo data.

The catalog, UI and publishing workflow are original project code. The
dependencies are installed as packages and retain their upstream license files.
Vite collects bundled frontend notices in `frontend/dist/DEPENDENCY-LICENSES.md`.
Lucide supplies the interface icon set. DM Sans is distributed under the SIL
Open Font License 1.1 through Fontsource. The hero artwork is original generated
art for this project. The runtime stack uses five direct npm packages and eight
direct Python packages.

The optional local runtime uses the Apache-2.0 Docker SDK for Python. Studio
and the runtime share the existing MIT-licensed PyYAML validator dependency.
Their packages retain the upstream license files. VibeHub's relay and agent
are original code. The Inventory contract fixture is
attributed in the fixture and represents local compatibility testing.
Review and approve the Inventory creator's local image separately from
the catalog or any future distribution.
[Docker SDK license](https://github.com/docker/docker-py/blob/main/LICENSE) ·
[PyYAML license](https://github.com/yaml/pyyaml/blob/main/LICENSE)

The creator workflow template calls the MIT-licensed GitHub checkout and
artifact upload Actions at pinned upstream revisions. It uses PyYAML for
reading the recipe. VibeHub uses its existing manifest validator for review.
[Checkout license](https://github.com/actions/checkout/blob/v6.0.3/LICENSE) ·
[Upload artifact license](https://github.com/actions/upload-artifact/blob/v7.0.1/LICENSE)

Counter Journal is original test code and uses the official `node:22-alpine`
base image and the runtime test uses the official `python:3.12-alpine`
base for the separate relay. Both retain upstream components and notices.
[Node image project](https://github.com/nodejs/docker-node) ·
[Image recipe license](https://github.com/nodejs/docker-node/blob/main/LICENSE) ·
[Node.js licenses](https://github.com/nodejs/node/blob/v22.x/LICENSE) ·
[Python image project](https://github.com/docker-library/python) ·
[Python license](https://docs.python.org/3.12/license.html)

## Homepage artwork prompt

The built-in image generation tool produced
[`frontend/public/everyday-apps.webp`](../frontend/public/everyday-apps.webp).
The source image was resized and encoded as WebP for the catalog.

> Use case: product-mockup. Asset: transparent wide hero artwork for a warm, restrained consumer app catalog. A single cohesive sculptural desk still life made of softly rounded, matte molded clay objects: a cobalt/periwinkle app tile leaning slightly with a raised white checklist pictogram, a smaller peach tile with a white heart inset, a mint green open-top storage box holding two cream paper tabs, and one tiny sunny yellow four-point sparkle accent. Set these tightly together on a low, smoothly rounded lilac plinth, with realistic subtle contact shadows. The silhouettes read immediately and look like sophisticated tactile product icons, with elegant angled perspective from a camera slightly above front. Keep the composition wide, centered, full objects with around 8 percent transparent padding all around and little empty space between them. True transparent backdrop, genuinely isolated cutout with no wall, room, horizon, backdrop shapes or surface beyond the plinth. Gentle daylight from upper left, crisp soft edges. Periwinkle, mint, pastel coral, warm cream, and a small hint of yellow. No text, no numbers, no logos, no devices and no watermark.

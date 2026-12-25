# Release Process

kibana-py releases are **automated**. Pushing a version tag (`vX.Y.Z`) to GitHub runs
the release workflow, which validates the tag, builds the distribution, runs the
integration test suite against a live Elastic Stack as a release gate, publishes to
PyPI, and then creates the GitHub Release. You do **not** run `twine upload` or create
the GitHub Release by hand — doing so collides with the workflow.

The canonical definition of the pipeline is
[`.github/workflows/release.yml`](https://github.com/pedro-angel/kibana-py/blob/main/.github/workflows/release.yml);
this page explains how to drive it.

## How a release runs

A single action — pushing an annotated `vX.Y.Z` tag whose commit is on `main` — triggers
the whole pipeline:

```{mermaid}
flowchart TD
    push(["git push origin vX.Y.Z"]) --> validate
    validate["<b>validate-release</b><br/>tag reachable from main?<br/>tag == kibana/_version.py?<br/>CHANGELOG entry exists?"]
    validate -- "any check fails" --> halt(["release stops — nothing published"])
    validate -- "all pass" --> build["<b>build</b><br/>python -m build → twine check<br/>wheel-content guard → SBOM<br/>upload dist artifact"]
    validate -- "all pass" --> versions["<b>supported-versions</b><br/>resolve the supported Kibana pins"]
    versions --> integration["<b>integration</b> (one per pin)<br/>provision ES+Kibana+APM<br/>pytest -m \"not flaky\" (release gate)"]
    build --> pypi["<b>publish-pypi</b><br/>OIDC trusted publishing — no token"]
    integration --> pypi
    build --> ghrel["<b>publish-github-release</b><br/>generated notes + dist/* attached"]
    integration --> ghrel
    pypi --> ghrel
    pypi --> verifypypi["<b>verify-pypi</b><br/>clean install from PyPI<br/>installed version == tag?"]
    ghrel --> verifydocs["<b>verify-docs</b><br/>Read the Docs built stable<br/>for this commit?"]
```

Jobs, in order (source of truth: `release.yml`):

| Job | Runs after | Permissions | What it does |
|-----|-----------|-------------|--------------|
| `validate-release` | tag push | `contents: read` | Fails the release unless: the tagged commit is reachable from `origin/main`; the tag equals `v` + `__versionstr__` in `kibana/_version.py`; and `CHANGELOG.md` has a `## [X.Y.Z]` heading. |
| `build` | `validate-release` | `contents: read` | Installs `.[build]`, runs `python -m build`, `twine check`, a wheel-content guard (must contain `kibana/py.typed`; must **not** contain `tests/`, `docs/`, `examples/`), generates a CycloneDX SBOM, and uploads the `dist` artifact. |
| `supported-versions` | `validate-release` | `contents: read` | Resolves the supported Kibana pins (`scripts/checks/supported-versions.py --matrix`) into the matrix the integration gate runs on. |
| `integration` | `supported-versions` | `contents: read` | One job per supported Kibana pin. Installs `.[dev,all,probe]`, provisions a live Elasticsearch + Kibana + APM stack (`scripts/ci-stack-up.sh`), and runs the integration suite (`make test-integration-ci`, i.e. `pytest -m "not flaky"`) as a **required release gate** — runs in parallel with `build`; a failing test here blocks publish. |
| `publish-pypi` | `build` + `integration` (both explicit) | `contents: read`, `id-token: write` | Downloads `dist`, removes `*.json` (the SBOM is not a PyPI artifact), and publishes the wheel + sdist to PyPI via **OIDC trusted publishing** — no API token. Runs **before** the GitHub Release (see below). |
| `publish-github-release` | `build` + `integration` + `publish-pypi` | `contents: write` | Downloads `dist` and, with the runner's `gh` CLI (no third-party action), creates the GitHub Release for the tag with auto-generated notes and attaches every `dist/*` file (wheel, sdist, SBOM). If a release for the tag already exists, it uploads the files to it again (`gh release upload --clobber`), so a re-run is safe. |
| `verify-pypi` | `publish-pypi` | none | Installs `kibana-py==X.Y.Z` from PyPI into a clean virtual environment, retrying for up to 15 minutes while the index updates, and fails unless the installed package reports `X.Y.Z`. A red result means the published package needs investigating, not that the release did not ship. |
| `verify-docs` | `publish-github-release` | none | Waits up to 30 minutes for Read the Docs' `stable` build of the tagged commit and fails if it failed or never finished (see [Read the Docs](#read-the-docs)). |

**Why PyPI publishes first.** Earlier releases (the 0.1.x line, April 2026) hit this
exact ordering hazard: CI runs for tags `v0.1.3` through `v0.1.8` each show
`publish-github-release` succeeding — creating a public tag *and* a GitHub Release with
attached artifacts — while `publish-pypi` failed in the same run, leaving a public
release with no installable package on PyPI (those five releases were later deleted once
`v0.1.9` shipped cleanly). Publishing PyPI first makes that failure mode structurally
impossible: if `publish-pypi` fails, `publish-github-release` never runs (it now
depends on `publish-pypi`), so the tag stands alone with no dangling public release. The
inverse failure — PyPI publishes, the GitHub Release step then fails — is recoverable by
simply re-running `publish-github-release` from the Actions tab (it is safe to re-run;
see [If a job fails](#if-a-job-fails)), whereas a duplicate PyPI upload of the same
version is refused by PyPI (no recovery path). Both `publish-pypi` and
`publish-github-release` now also list `integration` directly in their `needs:`, not
just transitively through each other, so an edit to either job in the future can't
silently drop the release gate.

## One-time setup

These are configured once for the project, not per release.

### PyPI trusted publishing (OIDC)

`publish-pypi` authenticates to PyPI with a short-lived OIDC token (`id-token: write`),
so **no PyPI API token or `~/.pypirc` is involved in a release**. This requires a
one-time *trusted publisher* registered on PyPI for the project:

- Project: `kibana-py`
- Owner / repository: `pedro-angel/kibana-py`
- Workflow filename: `release.yml`
- Environment: none (the `publish-pypi` job in `release.yml` declares no environment)

Register it under **PyPI → the project → Settings → Publishing** (for a brand-new
project, add a *pending* publisher first). See the
[PyPI trusted publishing guide](https://docs.pypi.org/trusted-publishers/).

:::{note}
If you want a deployment-gate (manual approval before publish), add an
`environment: release` line to the `publish-pypi` job in `release.yml`, create a
GitHub Environment named `release` with the desired protection rules, and add that
environment name to the trusted publisher on PyPI.
:::

### Read the Docs

Documentation is built by Read the Docs from
[`.readthedocs.yaml`](https://github.com/pedro-angel/kibana-py/blob/main/.readthedocs.yaml)
(Ubuntu 24.04, Python 3.14, install `.[docs]`, `fail_on_warning: true`, builds HTML +
PDF + ePub). RTD builds on each push/tag via its webhook. `latest` tracks `main`;
`stable` tracks the highest non-prerelease tag.

One-time setup is an RTD project
[imported from the GitHub repo](https://docs.readthedocs.io/en/stable/intro/import-guide.html)
by a maintainer with admin access to the RTD account that owns `kibana-py`. After the
first tag, confirm in the RTD dashboard that the new version built and is activated, and
that `stable` points at it.

Each release run then checks this for you: its last job, **Verify Read the Docs build**,
waits up to 30 minutes for RTD's `stable` build of the tagged commit and fails if that
build failed or never finished. It reads RTD's public builds API
(`https://readthedocs.org/api/v3/projects/kibana-py/versions/stable/builds/`), which
needs no token. The job runs after PyPI and the GitHub Release are published, so a red
result means the docs need fixing, not that the release did not ship.

### Local tools

For local checks you only need the dev environment:

```bash
make setup PYTHON=python3.11   # requires-python is >=3.11
```

Watching the release run also uses the [`gh` CLI](https://cli.github.com/)
(`gh auth login` with repo access) — optional; the GitHub **Actions** tab works too.

A PyPI/TestPyPI **API token** is needed *only* for the optional manual dry-run
([below](#optional-local-dry-run-to-testpypi)) — never for an automated release.

## Pre-release checklist

- [ ] `make check` passes (hooks, lint, dependency audit, SAST, unit tests, docs)
- [ ] `make test-python-matrix` passes (multi-Python unit matrix via nox; fails closed if any supported interpreter is missing — install them via pyenv)
- [ ] The whole unit suite, the `ipv6` tests included, passes with 0 failed and 0 skipped at the release commit on a machine with IPv6 (`make setup`, then `.venv/bin/pytest tests/unit/`). `make test` and `make dod` leave the `ipv6` tests out, because cloud sessions have no IPv6; CI runs them on every PR
- [ ] `make test-integration` passes locally against a live stack — recommended for fast feedback before tagging; the tagged release also runs it as a **required gate** in CI (the `integration` job — see [How a release runs](#how-a-release-runs)), so a failure there blocks publish even if this local step is skipped
- [ ] Documentation builds clean: `make docs` (already covered by `make check`) (HTML with `-W` + linkcheck, matching RTD's `fail_on_warning`)
- [ ] Version bumped in `kibana/_version.py`
- [ ] `CHANGELOG.md` updated (entry **and** reference links)
- [ ] `docs/source/changelog.md` updated with a matching entry for the version (this file ships with the built docs and is not auto-generated from the root `CHANGELOG.md` — see [Step 2](#2-update-the-changelog))
- [ ] For a new minor version (`X.Y.0`): the Supported Versions table in `SECURITY.md` and the **Current stable** line under Support in `docs/source/changelog.md` name the new `X.Y.x` line

## Step by step

Set a shell variable for the version; it is used from Step 4 onward to keep the tag and
verification commands consistent:

```bash
VERSION=X.Y.Z   # the version you are releasing
```

### 1. Bump the version

The version lives in **one** place — `kibana/_version.py`:

```python
# kibana/_version.py
__versionstr__ = "X.Y.Z"
```

`pyproject.toml` declares `dynamic = ["version"]` and reads this file via
`[tool.hatch.version]`, so **do not** edit a version in `pyproject.toml` — there isn't
one. `validate-release` reads the same file, so the tag must equal `v$VERSION`.

### 2. Update the changelog

Add a dated entry (the workflow checks the `## [X.Y.Z]` heading exists):

```markdown
## [X.Y.Z] - YYYY-MM-DD

### Added
- ...

### Fixed
- ...
```

Also update the reference-link footer at the bottom of `CHANGELOG.md`: add the
`[X.Y.Z]` compare/tag link and re-base the `[Unreleased]` compare range on `vX.Y.Z`.

Also mirror a (typically shorter) entry into
[`docs/source/changelog.md`](https://github.com/pedro-angel/kibana-py/blob/main/docs/source/changelog.md)
— it ships with the built docs (Read the Docs, PyPI project links) and is **not**
generated from the root `CHANGELOG.md`, so it drifts silently if a release skips it.
Add the same `## [X.Y.Z] - YYYY-MM-DD` heading (with a `(vX.Y.Z)=` MyST anchor above
it) and update its own reference-link footer the same way.

### 3. Land the release commit on `main`

`validate-release` runs `git merge-base --is-ancestor <tagged-commit> origin/main` and
**fails the release** if the tag is not on `main`. Land the version + changelog change on
`main` first through the normal
[contribution workflow](https://github.com/pedro-angel/kibana-py/blob/main/CONTRIBUTING.md)
(branch → PR → merge). Then check out `main` and confirm the commit you are about to tag:

```bash
git checkout main && git pull
git log -1 --oneline    # confirm this is your version-bump + changelog commit
```

### 4. Tag and push — this publishes

```bash
git tag -a "v$VERSION" -m "Release $VERSION"
git push origin "v$VERSION"
```

That tag push is the release. Watch it run and confirm every job is green — with the
[`gh` CLI](https://cli.github.com/) (authenticated), or from the repository's
**Actions → Release** tab:

```bash
gh run watch "$(gh run list --workflow release.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
```

### 5. Verify

- **PyPI:** the release run's **Verify PyPI install** job passed (a clean install of the
  tagged version from PyPI reports that version). To check by hand as well:

  ```bash
  python3.14 -m venv /tmp/verify && /tmp/verify/bin/pip install "kibana-py==$VERSION"
  /tmp/verify/bin/python -c "from kibana import Kibana, AsyncKibana; print('ok')"
  rm -rf /tmp/verify
  ```

- **GitHub Release:** a release for `vX.Y.Z` exists with generated notes and the wheel,
  sdist, and `sbom.cdx.json` attached.
- **Read the Docs:** the release run's **Verify Read the Docs build** job passed (the
  `stable` build of the tagged commit succeeded); the version selector shows it and
  `stable` points at it.

## If a job fails

| Symptom | Cause | Fix |
|---------|-------|-----|
| `validate-release`: "not reachable from origin/main" | Tag is on a branch not merged to `main` | Merge to `main`, delete the tag (`git push --delete origin vX.Y.Z`), re-tag the `main` commit. |
| `validate-release`: "Tag … does not match" | Tag ≠ `v` + `__versionstr__` | Fix `kibana/_version.py` or the tag so they agree. |
| `validate-release`: changelog grep fails | No `## [X.Y.Z]` heading | Add the changelog entry, re-tag. |
| `build`: wheel-content guard fails | sdist/wheel packaging changed | Check `[tool.hatch.build.targets.*]` include/exclude in `pyproject.toml` (this project uses hatchling — there is no `MANIFEST.in`). |
| `publish-pypi`: auth / "not a trusted publisher" | Trusted publisher not registered | Complete the [PyPI trusted publisher setup](#pypi-trusted-publishing-oidc). |
| `publish-pypi`: "File already exists" | This version was already uploaded (e.g. a manual `twine upload`) | You cannot re-publish a version. Bump to a new version; never manually upload a version you intend to release via the workflow. |
| `verify-pypi`: "did not install from PyPI within 15 minutes" | PyPI had not served the new version yet, or the install failed (read the pip output in the log) | If `publish-pypi` succeeded, re-run the job; if it fails again, install by hand as in [Verify](#5-verify) and investigate. The package is already published, so don't delete the tag. |
| `verify-pypi`: "PyPI installed X, expected Y" | The index served another version, or `kibana/_version.py` in the wheel differs from the tag | Check the files on the PyPI page for the version. A wrong published file needs a new patch release; a version cannot be re-uploaded. |
| `Verify Read the Docs build` fails | RTD's `stable` build of the tag failed (its image, `.readthedocs.yaml`, or the PDF/ePub formats, none of which `make docs` covers), or never finished | Open the build link in the job log, fix the docs in a PR, and merge. RTD rebuilds `stable` on the next tag; to rebuild now, use "Build version" on the RTD dashboard. The package is already published, so don't delete the tag. |

**Recovering a failed run.** `publish-pypi` runs *before* `publish-github-release`, so a
`publish-pypi` failure means nothing was published at all yet (no GitHub Release, no PyPI
package) — just fix the cause and re-run the failed job from the **Actions** tab, or
delete and re-push the tag (`git push --delete origin "v$VERSION"` then re-tag `main`),
which re-runs the pipeline from `validate-release`. If `publish-pypi` succeeds and
`publish-github-release` then fails, the package is already on PyPI but the tag has no
GitHub Release yet — re-running `publish-github-release` from the **Actions** tab is safe
(if an earlier attempt already created the release, it uploads the files to it again rather than erroring). Re-running
`publish-pypi` itself succeeds only if that version was never uploaded — PyPI refuses to
replace an existing version, so if it already published you must bump to a new version.

## Optional: local dry-run to TestPyPI

:::{warning}
This is an **optional local sanity check**, not a release step. Production publishing is
automated (see [How a release runs](#how-a-release-runs)). Nothing here is required to
ship a release.
:::

To exercise packaging end-to-end before tagging, build locally and upload to TestPyPI
using a TestPyPI API token in `~/.pypirc`. The **`--repository testpypi`** flag is what
keeps this off production PyPI — without it, `twine upload` targets real PyPI:

```bash
rm -rf dist/                                 # avoid uploading stale builds
make build                                   # python -m build + twine check
twine upload --repository testpypi dist/*
python3.14 -m venv /tmp/testpypi \
  && /tmp/testpypi/bin/pip install \
       --index-url https://test.pypi.org/simple/ \
       --extra-index-url https://pypi.org/simple/ kibana-py
rm -rf /tmp/testpypi
```

## Appendix: emergency manual publish (fallback only)

:::{warning}
Use this **only** if automated OIDC publishing is unavailable. Do **not** run it and also
push the tag — the workflow would try to publish the same version and fail with "File
already exists". Pick one path.
:::

With a PyPI API token in `~/.pypirc`:

```bash
rm -rf dist/
make build
twine upload dist/*          # NOTE: no --repository flag = production PyPI
```

Then create the GitHub Release and tag by hand to match. Prefer fixing the automated
path over relying on this.

## References

- [`.github/workflows/release.yml`](https://github.com/pedro-angel/kibana-py/blob/main/.github/workflows/release.yml) — the pipeline (source of truth)
- [PyPI trusted publishers](https://docs.pypi.org/trusted-publishers/)
- [Semantic Versioning](https://semver.org/) · [PEP 440](https://peps.python.org/pep-0440/)
- [Python Packaging Guide](https://packaging.python.org/)

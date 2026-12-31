# Releasing

[The Wheels workflow](../.github/workflows/wheels.yml) builds a wheel for each supported platform and tests it on a machine without Blood. Pull requests and pushes to main stop there. Pushing a version tag also publishes to PyPI.

## One-time setup

1. On PyPI, add a [pending trusted publisher](https://pypi.org/manage/account/publishing/) with project name `bloodvector`, owner `abhinab1751`, repository `BloodVector`, workflow `wheels.yml` and environment `pypi`.
2. In the GitHub repository settings, create an environment named `pypi`. Add yourself as a required reviewer so that every release waits for your approval.

## Each release

1. Update `version` in [pyproject.toml](../sdk/python/pyproject.toml) and merge it into main.
2. Tag that commit and push the tag, for example `git tag v0.1.0 && git push origin v0.1.0`.

PyPI never accepts the same version twice, so a mistake needs a new version number. Only wheels are published. On an unsupported platform, pip then reports that no matching version exists instead of installing a package without a worker.

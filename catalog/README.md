# Library catalog

The full Luma compiler (0.10.9 or later) reads `catalog/NAME.toml` on the `main` branch of this repository when you install a package by name. Each entry points to a commit that already contains the release. See [sqlite.toml](sqlite.toml) for an example.

1. Merge and test the package first. Check the name, version and library entry in its `luma.toml`.
2. Open a second pull request for the catalog. Put `latest` first and start each release on its own line. Use a quoted `X.Y.Z` key, an HTTPS Git URL, the full lowercase commit ID and a relative `subdir` if needed.
3. Keep previous releases in place. Publish fixes under a new version. Change `latest` when the release should become the default.

A project using `luma install sqlite` gets the version marked `latest`. To choose a particular release, run `luma install sqlite@0.1.0`. Both commands save a Git pin. Restoring that project with `luma install --locked` only needs the pinned repository.

Teams can share libraries directly with `luma install --git URL --tag TAG` without adding them to this catalog.

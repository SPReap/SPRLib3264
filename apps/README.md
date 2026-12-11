# Apps

One folder per app. Each folder holds what we changed to make the app run on old Android,
not a copy of the whole upstream project:

- `README.md` – what the app is, the upstream project and version, what we changed, the minimum Android version
- `LICENSE` – the upstream license text, unchanged
- `patches/` – our changes as patch files (applied on top of a fixed upstream tag)
- `build/` – scripts that fetch the upstream source and build the app

Workflows must live in `.github/workflows/` at the repository root, so each app's workflow files
start with the app's folder name (for example `xray-api19-test.yml`).

Ready-made APKs, cards and icons are not stored here: they go to the repository's Releases
(the store's catalog is built from them).

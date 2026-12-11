# xray-api19

Xray-core built to run on Android 4.4 (API 19).

- Upstream: https://github.com/XTLS/Xray-core (license: MPL-2.0, see `LICENSE` once added)
- Status: experiment. `.github/workflows/xray-api19-test.yml` builds several Xray/Go combinations
  and runs each in an Android 4.4 and an Android 8.0 emulator.
- Changes to upstream: none yet. If the build needs changes, they go to `patches/` as patch files.
- Next: a small Java app (VpnService) around the core, with a simple interface.

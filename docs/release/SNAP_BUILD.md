# Building the Pinky Flow snap (amd64 and arm64)

Status 2026-12-07: **the snap has never been built.** Everything below is the procedure, not a record of a build. `tests/test_snap_config.py` and `scripts/release/preflight.py --network` check the recipe statically: commands match entry points, every dependency is pinned, every binary dependency has a cp312 wheel for x86_64 and aarch64, and the referenced files exist.

## What makes the build reproducible

| Input | Pinned by |
|---|---|
| Source | One git commit, built from a clean clone (never the working copy: `source: .` would copy `.venv/`, `data/` and anything untracked into the build) |
| Python packages | `snap/constraints.txt`: every runtime package, transitive ones included, at an exact version |
| Base system | `base: core24` (Ubuntu 24.04, Python 3.12). Record the revision the build used (below) |
| Build tool | Record `snapcraft --version`; use the same version for both architectures |

Snaps are not bit-for-bit reproducible (squashfs timestamps, Ubuntu archive updates to `stage-packages`). Two builds of the same commit install the same Python code; the build manifest records the deb versions so differences can be traced.

## One-time setup (needs root; per build machine)

```bash
sudo snap install snapcraft --classic
sudo snap install lxd
sudo lxd init --auto
sudo usermod -aG lxd "$USER"     # then log out and back in
snapcraft --version              # write this down
```

## Build

Same steps on each architecture. Each machine builds only its own architecture (`platforms:` in `snap/snapcraft.yaml` lists `amd64` and `arm64`, both build-on = build-for). No cross-compiling: dbus-python and PyGObject are compiled during the build, and the wheels are architecture-specific.

```bash
COMMIT=<the release commit>
rm -rf ~/pinky-build && git clone --no-local ~/projects/pinky- ~/pinky-build
cd ~/pinky-build && git checkout --detach "$COMMIT"
git status --porcelain            # must print nothing

export SNAPCRAFT_BUILD_INFO=1     # writes snap/manifest.yaml (package versions) into the snap
snapcraft pack                    # amd64 host -> pinky-ai_1.0.0_amd64.snap; arm64 host -> ..._arm64.snap

sha256sum pinky-ai_*.snap | tee pinky-ai.sha256
unsquashfs -n -d /tmp/pinky-snap pinky-ai_*.snap snap/manifest.yaml snap/snapcraft.yaml
grep -E "^(snapcraft-version|snapcraft-os|build-packages)|core24" /tmp/pinky-snap/snap/manifest.yaml | head
```

Keep `pinky-ai.sha256` and `manifest.yaml` next to the release notes.

### Getting an arm64 build host

Pick one; all build natively:

1. **An arm64 machine with Ubuntu 24.04 or newer**: a Raspberry Pi 5 (8 GB; the build compiles C extensions), an Ampere/Graviton cloud VM, or an arm64 laptop. Same commands as above.
2. **`snapcraft remote-build`** (Launchpad builders). **Ask the owner first:** it uploads the source to Launchpad, needs a Launchpad account, and the build log and source are public unless the project is private. Not used so far.

An arm64 build on an amd64 host through QEMU is not supported for this recipe.

## Check the built snap (before installing)

```bash
unsquashfs -l pinky-ai_*.snap | grep -E "bin/pinky-flow|libportaudio|wl-copy|assets/(icons|animation)" | head
unsquashfs -l pinky-ai_*.snap | grep -cE "/(core|tools|voice|kokoro_intel)/"   # assistant code: shipped but unused (debt)
```

## Install and test

```bash
sudo snap install --dangerous ./pinky-ai_1.0.0_$(dpkg --print-architecture).snap
snap connections pinky-ai
sudo snap connect pinky-ai:audio-record
.venv/bin/python scripts/release/manual_validation.py --only snap
```

Then run `docs/release/RELEASE_CHECKLIST.md` §3.

### Check first: PortAudio inside strict confinement

Unverified risk, found by reading the code, not by a build. `sounddevice` finds PortAudio with `ctypes.util.find_library("portaudio")`. On Linux that asks `ldconfig -p`, which reads the host's `/etc/ld.so.cache`, not the snap's staged `libportaudio2`. It may load on a machine that has `libportaudio2` installed (this one does) and fail with "PortAudio library not found" on a clean machine. Test on a host **without** `libportaudio2`:

```bash
dpkg -l libportaudio2 | tail -1     # should show it is NOT installed on the test host
snap run --shell pinky-ai.pinky-flow -c \
  'python3 -c "import sounddevice; print(sounddevice.get_portaudio_version())"'
```

If it fails, the usual fix is to load the staged library by absolute path before importing `sounddevice`. That needs a small code change and a rebuild.

## Regenerating `snap/constraints.txt`

After changing pins in `pyproject.toml`, regenerate the constraints from a Python 3.12 environment that has the Flow dependencies plus the `dbus` extra installed, then run `pytest tests/test_snap_config.py` and `scripts/release/preflight.py --network`.

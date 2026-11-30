# TTWVR 1.1.9: experimental RT and Frame Gen on Linux

Download: https://github.com/ethanfel/ttwvr-linux/releases/tag/fg-rt-experimental-v0.1.0

This optional package enables the mod author's frame-generation presenter through Proton. Ray tracing uses the original mod's existing helper and can be enabled independently. Both ran on WiVRn / Quest 3 / RTX 5090 at 120 Hz, with user confirmation.

**Known FG issues:** slightly split/doubled edges were reported, along with WiVRn estimated motion-to-photon readings around 200–250 ms without FG and sometimes several thousand ms with it. These readings are not an independent measurement of physical display delay. The cause remains unresolved. Use Frame Gen Off if its appearance or response is worse for you.

This is the author's depth/motion reprojection frame generator, not NVIDIA DLSS Frame Generation. The stable Linux install defaults are unchanged.

## Requirements

- An already working TTWVR 1.1.9 Linux DLSS installation using the project's supported Proton/Wine OpenXR setup: https://github.com/ethanfel/ttwvr-linux/blob/main/docs/installation.md
- The complete original TTWVR directory, including its D3D12 helpers and NVIDIA dependencies. This package does not contain those files, the game, or the author mod.
- Python 3 for registration. No compiler is needed for the prebuilt DLL.
- A separate test profile and Wine prefix are recommended. Only the tested RTX 5090 configuration has physical validation; other hardware remains unvalidated.

## Ray tracing only

In the original mod's VR Settings, set **Ray Tracing: On**, **Frame Gen: Off**, and keep the already working DLSS settings. The original D3D12/DXR helper, including Ray Reconstruction, performed the work in this test. No additional RT binary patch or shared-image layer is required for RT alone.

Keep **Fov Render: 0% (Off)** for the tested configuration. Fov Render has not been validated in this experiment.

## Enable frame generation

1. Extract the entire ZIP into a permanent directory. Do not copy its DLL into the game or Proton system directories. In a terminal, change into the extracted directory containing `register.py` and `XR_APILAYER_TTWVR_shared_images.json`.
2. Close the game and processes using the selected test prefix. Replace the example prefix below with your actual directory containing `system.reg` (usually ending in `/pfx`). Run as your desktop user, without sudo:

```sh
python3 register.py --prefix /absolute/path/to/test/pfx --layer-dir "$PWD" --dry-run
python3 register.py --prefix /absolute/path/to/test/pfx --layer-dir "$PWD"
```

Registration creates a timestamped backup and changes only this layer's entry in that prefix. It does not change the default OpenXR runtime. If you previously registered this same layer from another directory, disable the old registration with its old `--layer-dir` first; do not enable two copies.

3. Add `TTWVR_SHARED_IMAGES=1` to your existing working Linux launch command. For example, Steam launch options using the prepared launcher:

```text
TTWVR_SHARED_IMAGES=1 /absolute/path/to/launch-ttwvr.sh -- %command%
```

Use your existing launcher path. Keep WiVRn running with the headset connected. Keep **Upscaler: DLSS**, your existing quality/resolution, and set **Frame Gen: On** in VR Settings. Restart once after first enabling it so the original mod allocates its FG resources. Subsequent in-game On/Off switching worked in this test. Native FSR with FG remains unvalidated.

4. Test FG with **Ray Tracing: Off** first, then test RT independently or together. Higher displayed FPS is not the same as higher game simulation/input FPS. One measured physical RT+FG interval was about 30 real + 89 generated frames/s at 120 Hz.

### Custom WiVRn builds

Use the OpenXR runtime manifest belonging to the running WiVRn server. The first headset test failed when the launcher forced the system manifest while a custom server was running. In the public setup tool, set `xr_runtime` in `setup.json` before preparing/applying the Linux setup. It can point to the resolved target of `~/.config/openxr/1/active_runtime.json` or `active_runtime.x86_64.json`, provided that target is the matching WiVRn installation. Do not copy a relative-path manifest away from its runtime libraries.

## Verify and disable

`SharedImages.log` beside this DLL should show `shared_images_ready` for both eye images and increasing copy counts. Actual generation must also appear as **Frame Gen FILL** in `TTWVR.log`, with separate real/generated/repeated frame counts. A loaded DLL alone does not establish generation.

To stop generation, switch **Frame Gen: Off** in VR Settings. RT can stay independently enabled. To remove the compatibility layer as well, remove `TTWVR_SHARED_IMAGES=1` from the launch command and restart; alternatively set `DISABLE_TTWVR_SHARED_IMAGES=1`.

To disable its registry entry after closing the selected prefix:

```sh
python3 register.py --prefix /absolute/path/to/test/pfx --layer-dir "$PWD" --disable
```

Disable registration before moving/deleting the extracted directory.

## Source, license and checksums

`src/Layer.cpp` and `src/build.py` are the corresponding layer source and build script. Rebuild with Python 3, i686-w64-mingw32-g++, and OpenXR development headers:

```sh
python3 src/build.py --output /absolute/path/to/rebuilt-layer
```

Original package code is GPL-3.0-only; see LICENSE. The original author mod and NVIDIA SDK/runtime dependencies remain separate under their own licenses. The diagnostic timing build is not included.

`SHA256SUMS` records the packaged files. The reviewed DLL SHA256 is:

```text
ae77ab5786d2c6c56a0850e42ac9e4be01206a50b34e6f3ae209d73f043d3333
```

Full test results and limitations: https://github.com/ethanfel/ttwvr-linux/blob/main/docs/author-fg-rt-experiment.md

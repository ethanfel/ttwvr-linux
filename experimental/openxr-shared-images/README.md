# Experimental author frame generation on Proton

This standalone OpenXR layer allows TTWVR 1.1.9's own **Frame Gen** implementation to read shared headset images through the tested Proton bridge. It does not replace the author's renderer, upscaler, or frame-generation algorithm.

**Status: simulated tests passed; both RT and FG run on WiVRn/Quest 3. FG has reported split edges and high estimated latency, still unresolved.** Keep this opt-in and use a separate profile/prefix for testing. The normal installer and its recommended baseline remain unchanged.

See the [indoor/outdoor test record](../../docs/author-fg-rt-experiment.md) for real/generated/repeated frame counts, stereo previews, limitations, and RT results.

## Why it is needed

The author queries `IDXGIResource::GetSharedHandle` for each OpenXR eye image. The tested Wine/OpenXR bridge imports runtime images that do not provide the expected shared handles. Consequently the author sees zero headset images and never starts its FG presenter.

This layer exposes a matching ring of GPU-local D3D11 shared textures. Before releasing an acquired and successfully waited runtime image, it copies the corresponding shared texture into that image on the immediate context and flushes the GPU commands. It does not map image memory to the CPU or modify rendering bindings.

It also preserves the caller's initialized D3D11 image headers across the tested Proton bridge's internal-array copy. Unsupported swapchains and initialization failures retain the original-image path. Once proxy images have been exposed, ownership errors return an OpenXR error instead of silently switching image identities mid-session.

The existing Linux full-size DLSS output fallback stays installed. This experiment does not enable the author's previously broken direct-output path.

## Prebuilt package

[Download experimental v0.1.0](https://github.com/ethanfel/ttwvr-linux/releases/tag/fg-rt-experimental-v0.1.0) for the tested 32-bit layer, registration tool, matching source and GPL license. Follow its [quick-start guide](RELEASE-README.md). No game files, author mod binaries, NVIDIA SDKs or NVIDIA runtime DLLs are bundled.

## Build

Requirements: Python 3, a 32-bit MinGW C++17 compiler (`i686-w64-mingw32-g++`), and OpenXR development headers, including `openxr_loader_negotiation.h`.

```sh
python3 experimental/openxr-shared-images/build.py --output /absolute/path/to/ttwvr-shared-images
python3 experimental/openxr-shared-images/test_registration.py
```

The build is self-contained and requires no NVIDIA SDK. The original mod and its NVIDIA dependencies remain separate under their respective licenses. This layer's source is GPL-3.0-only.

## Enable in a test prefix

Start with a working TTWVR 1.1.9 Linux DLSS installation. Close the game and processes using the selected Wine prefix first. Use the actual prefix directory containing `system.reg` (usually `compatdata/.../pfx`), not its parent.

```sh
python3 experimental/openxr-shared-images/register.py \
  --prefix /absolute/path/to/test/pfx \
  --layer-dir /absolute/path/to/ttwvr-shared-images \
  --dry-run

python3 experimental/openxr-shared-images/register.py \
  --prefix /absolute/path/to/test/pfx \
  --layer-dir /absolute/path/to/ttwvr-shared-images
```

Registration creates a timestamped registry backup, updates only this layer's entry, and leaves the OpenXR runtime selection unchanged. It refuses to modify a prefix detected as active.

Add `TTWVR_SHARED_IMAGES=1` to the environment of the existing launch command. For example, with the prepared Fluorine launcher:

```text
TTWVR_SHARED_IMAGES=1 /absolute/path/to/launch-ttwvr.sh -- %command%
```

Keep **Upscaler: DLSS**, set **Frame Gen: On**, then restart the game for the first test so its FG resources are allocated. Keep the existing resolution and quality settings. Native FSR with FG has not been validated; the inspected author readiness path excludes native FSR.

**Ray Tracing** is a separate setting. The original RT helper initialized and applied lighting under the tested Proton setup without this layer or an additional RT binary patch. For a first FG test, start with RT Off; test RT separately, then together. The complete original `TTWVR` directory, including its `D3D12` dependencies, is required.

## Disable

Remove `TTWVR_SHARED_IMAGES=1` from the launch environment, or add `DISABLE_TTWVR_SHARED_IMAGES=1`, and restart. Set **Frame Gen: Off** for the established baseline.

To disable the registry entry as well, after closing the selected prefix:

```sh
python3 experimental/openxr-shared-images/register.py \
  --prefix /absolute/path/to/test/pfx \
  --layer-dir /absolute/path/to/ttwvr-shared-images \
  --disable
```

## Evidence and limits

`SharedImages.log` is written beside the layer DLL. Expect `shared_images_ready` for both eye swapchains and increasing `copied` counts. These alone are insufficient evidence of frame generation.

The original `TTWVR.log` should contain `Frame Gen FILL` with separate game, generated and repeated-picture counters. Under a controlled 45 real FPS test at simulated 90 Hz, it reported 44.9 real + 44.9 generated FPS, with one repeated picture over 28.9 seconds. An uncapped RT outdoor test reported about 35 real + 54 generated FPS. Generated updates do not make a 35 FPS simulation respond like a 90 FPS simulation.

Validate both eyes, motion, hands, HUD/text, transitions and actual comfort on the headset. The simulated tests do not validate WiVRn streaming or latency. This layer adds one full-resolution GPU copy per released color image and consumes additional VRAM for its shared image rings.

Reference API contracts: [shared handles](https://learn.microsoft.com/en-us/windows/win32/api/dxgi/nf-dxgi-idxgiresource-getsharedhandle), [GPU resource copy](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-id3d11devicecontext-copyresource), [OpenXR release ownership](https://registry.khronos.org/OpenXR/specs/1.1/man/html/xrReleaseSwapchainImage.html).

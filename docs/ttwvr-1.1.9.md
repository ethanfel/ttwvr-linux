# TTWVR 1.1.9 Linux port

The Linux patch tool supports the exact supplied **TTWVR 1.1.9** archive,
retaining support for 1.1.3 through 1.1.8. Install the complete original archive
and follow [the update procedure](maintenance.md#update-an-existing-installation).
No game, TTWVR or vendor binaries are redistributed.

## Archive changes and tested settings

Compared with 1.1.8, the archive contains 778 files: seven changed, one added
and none removed. The changed files are `TTWVR.dll`, `TTWVR.dat`, `TTWVR.ini`,
the DLSS/RT/voice helpers and `meta.ini`. The new file is
`NVSE/Plugins/TTWVR/D3D12/D3D12Core.dll`. The bundled DXVK renderer and
`nvngx_dlss.dll` are unchanged. This comparison is not the author's feature
changelog or a claim that every changed helper was tested.

The new INI keys default to **Frame Gen=On** and **Fov Render=65%**.
This Linux validation used **Frame Gen=Off**, **Fov Render=0% (Off)** and
**Ray Tracing=Off**. Use these settings for the tested baseline. Later
[optional RT/FG testing](author-fg-rt-experiment.md) demonstrated both on
WiVRn/Quest 3, with FG edge artifacts and high estimated latency reported.
Foveated rendering remains outside this validation.

**Check addons that replace `TTWVR.dat`.** The resource pack changed in 1.1.9.
An older addon can override the entire new pack even if the base mod was
updated correctly. Use a matching addon release or disable that addon before
activating 1.1.9. Addons with version-specific hooks also need separate checks.

## Patch audit

| Patch | 1.1.9 location |
|---|---|
| Bundled renderer activation | RVA `0x5c49bc`, file `0x5c3dbc` |
| Wine Vulkan module lookup | File `0xd5c1e0` |
| Shared DLSS output capability | RVA `0x5d91e5`, file `0x5d85e5` |
| Embedded FSR startup | RVA `0x5d9637`, thunk `0x284b1` → `0x627860` |
| FSR initialization flag | RVA `0x1ded298` |

Instruction windows, branch targets, padding and relocation exclusions were
checked against 1.1.8. The startup trampoline retains the original call.
Diagnostic globals were mapped individually; the legacy-post counter moved
to another function and was verified through both its reset and increment.
Unknown and already-patched binaries are rejected. All 21 DLSS/FSR/combined
outputs for 1.1.3 through 1.1.9 matched their exact hash guards, retaining
unchanged outputs for the six older versions.

The installer passed preflight against original 1.1.9 files. Its suite passed
44 tests with one opt-in mount test skipped, including a run on the latest
public main checkout with this patch applied.

| Input / candidate | SHA-256 |
|---|---|
| Archive | `1370b1446621be455d96b7c57d60a337d1f0880d4cf9c3472a78df348d87db11` |
| Original TTWVR.dll | `1cffc5d2387d9745cfb5fd52512071bb5b58533e39be7d79ca3a5813d876624d` |
| DLSS, 22 changed bytes | `312423a1d4c8cef7ad0255b1b8d7ba0a4e66096813097dc3885d1e35e503413c` |
| FSR, 354 changed bytes | `3e9b583ac65dfbfe17b1d01ab4275ac2c79ca0fdcdeeb3b7ab467c9bd8784554` |
| Combined, 356 changed bytes | `b5340e6c569d4105ea5af8bdb17b4581f0f7dafc0c53dccd5ad91175f0b7027b` |

## Saved-game GPU checks

Tests used an isolated native Fluorine profile, CachyOS WineOpenXR-fix Proton,
NMC/generated TTW LOD, copied saves and Monado's simulated headset at 90 Hz.
The diagnostic layer only captured images; its rendering effects were disabled.
Each save was loaded before capturing the scene.

| Mode | Input → per-eye output | Scenes |
|---|---|---|
| DLSS Quality, 200% | 2944×2208 → 5888×4416 | Big Town and school; translated-head school |
| Vulkan FSR Quality, 100% | 1984×1488 → 2944×2208 | School and translated-head school |

Every capture set contains two consecutive frames from both eyes with
matching display times, a 63 mm eye separation and fresh scene pixels.
A 0.2 m simulated head translation changed both views. Four DLSS NGX
evaluations returned success (`0x1`) on alternating eye features. Native FSR
reported initialized/active with advancing counters, no native failure and
no refused output copy. Both stereo previews showed coherent, nonblank scenes.

These are functional rendering checks, not a DLSS-versus-FSR benchmark. The
modes used different resolutions. Simulated-runtime timing does not establish
WiVRn streaming performance, physical-headset latency or visual comfort.

![1.1.9 DLSS stereo preview](evidence/ttwvr119-dlss-stereo.png)

![1.1.9 Vulkan FSR stereo preview](evidence/ttwvr119-fsr-stereo.png)

[Machine-readable audit and capture checks](evidence/ttwvr119-20261130.json)

## Remaining coverage

Custom interaction addons were excluded from renderer validation. The local
read-only holster diagnostic was updated to verified 1.1.9 addresses; the
32-byte anchor stride and scale constructor were checked. Twelve analyzer
tests, process-exit/storage-limit fixtures and a live private-game sample
passed. This does not establish a fix for holster drift or controller behavior.

The later [physical RT/FG test](author-fg-rt-experiment.md) is documented separately.
Foveated rendering, subtitle behavior, multiplayer, voice recognition and
long-session/controller coverage remain outside this validation. Keep a disabled copy of the previous
working base mod and its settings for rollback.

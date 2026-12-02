# TTWVR 1.2 Linux update — December 2, 2026

The supplied file is named **`TTWVR1.1.2 (2).zip`**, but its metadata and in-game startup log identify **TTWVR 1.2**, build **A5B314F9**, compiled December 1 at 16:36:35. This port accepts that exact build, not older files sharing a similar filename.

## Install or update

Follow the [Linux installation guide](installation.md) using the complete original archive. Keep the prior mod and configuration for rollback. Existing installations should prepare a fresh fixes directory and preserve their settings, saves and `TTWVR.state`; do not replace user configuration with the archive defaults.

The archive adds **Camera Tracking=Off** and **Drop Weapons=On**. The tested baseline retains **Ray Tracing=Off**, **Frame Gen=Off**, and **Fov Render=0%**, with DLSS Quality at 200%. These are baseline settings, not requirements for every optional feature.

**Update version-dependent addons separately.** `TTWVR.dat` changed again. An older Canteen package overrides the entire resource pack, and the installed Canteen/Alcohol pair shares a 1.1.9 addon DLL. Those two were disabled in the local update, retaining their files; other addons were not modified or validated. Match any addon that supplies `TTWVR.dat` to the new base before enabling it.

## Exact build and changes

- Archive SHA256: `19cbc89f2d70a3c825c1b2acc9d479c1a1efc953399dbd27c245ec1b87ae1418`
- Original `TTWVR.dll`: `31625212d1d9e9a70f427d18435bdc1cf38b7f7c6c5079795f9b21b3fdfc6950`
- Combined Linux `TTWVR.dll`: `1b208884eacb75c316357a6fca572d2670a6a596e63fe7a32bf8d9e4d79162d6`
- Original new resource pack: `a0995b9ec4ef29d0e0c48273dd86ea0896c9c97c8aa8b34791c37c4f84551a89`
- New DLSS helper: `2904e1a6cfc2dfd7ad714ab5f5a5bc661a8f27e0f1bf2fb8e9ac49225cd69a2d`

The archive contains 802 files: seven changed and 24 added compared with the supplied 1.1.9 archive, with none removed. Main plugin, resource pack, INI, metadata and DLSS/RT/voice helpers changed. This is a file comparison, not an inferred author changelog.

The same Linux renderer activation, Wine Vulkan lookup, full-size DLSS output fallback and native Vulkan FSR repairs were mapped to the new code. Patches check the exact original hash and instruction bytes, avoid PE relocation overlap and validate final hashes. FSR relative branches and padding were independently checked. The combined result changes 356 bytes; no vendor DLLs are distributed.

## Validation

RTX 5090, supported CachyOS Proton, simulated Monado headset at 90 Hz, copied school save, isolated prefix/profile, no interaction addons, NMC or custom LOD:

| Path | Render → output per eye | Evidence |
|---|---|---|
| DLSS Quality, 200% | 2944×2208 → 5888×4416 | Output counters advance; alternating eye NGX evaluations return success; consecutive stereo captures and 0.2 m head translation pass |
| Vulkan FSR Quality, 100% | 1984×1488 → 2944×2208 | Native FSR initialized/active, evaluation counter advances, no refused copy; consecutive stereo captures and head translation pass |

![1.2 DLSS stereo](evidence/ttwvr120-dlss-stereo.png)

![1.2 FSR stereo](evidence/ttwvr120-fsr-stereo.png)

All 24 exact DLSS/FSR/combined patch builds for supplied 1.1.3–1.2 archives pass. Installer/launcher checks: 44 passed, one opt-in mount check skipped. Original-archive installer preflight passes. The local read-only holster logger was updated through verified references and constructors; 12 monitor tests and a live read passed. This does not establish a fix for holster drift.

## Optional RT/FG check

The new RT helper initialized with D3D12, DXR 1.1 and Ray Reconstruction. It reported 2,655 eye jobs and zero refused in the final interval, with about 1.02 ms helper GPU time per eye. A stereo capture was obtained. Startup included a roughly 21-second game-loop stall, so this is not a guarantee of fast startup on another cache/system.

![1.2 RT test stereo](evidence/ttwvr120-rt-stereo.png)

The existing experimental shared-image layer also initialized both eye rings and the threaded FG presenter. This 1.2 check did not capture separate generated-frame counts, so it does not revalidate the [1.1.9 FG results](author-fg-rt-experiment.md). Its reported split edges and WiVRn estimated-latency issues remain unresolved. The normal installer does not enable that experimental layer.

Physical 1.2 WiVRn comfort, controllers, addons, Camera Tracking, Drop Weapons, Fov Render, multiplayer and voice recognition remain unvalidated. Your normal Steam launcher continues to work after the local update. The original 1.1.9 mod and the earlier experimental test setup remain available for rollback/testing.

[Machine-readable patch and capture audit](evidence/ttwvr120-20261202.json)

# TTWVR 1.1.9: experimental author FG and RT on Proton

The author's frame-generation presenter works through an opt-in shared-image OpenXR layer. The original ray-tracing helper also initializes and applies lighting to both eyes. Both have now run on a physical WiVRn/Quest 3 headset, with user confirmation. FG still has reported visual artifacts and high estimated latency; neither feature is promoted to the stable installation baseline.

[Download the experimental binary and matching source](https://github.com/ethanfel/ttwvr-linux/releases/tag/fg-rt-experimental-v0.1.0). RT can be enabled separately; the shared-image layer is needed for the tested FG path.

[Build, enable, and disable the experimental layer](../experimental/openxr-shared-images/README.md).

## What changed

Frame generation was blocked because the author could not export the OpenXR eye images through `IDXGIResource::GetSharedHandle`. Its readiness counters had zero headset images. The new layer supplies shareable GPU images and copies them into runtime-owned images before release, following acquire/wait/release ordering. It also handles the tested Proton bridge's overwritten image headers.

The game, Vulkan renderer, author helpers, original algorithm and existing Linux DLSS fallback remain in use. No RT binary patch was needed for these warm-cache tests. RT uses the original D3D12/DXR helper, including its Ray Reconstruction path. The FG implementation tested here is the author's depth/motion reprojection presenter; this result does not establish NVIDIA DLSSG integration.

The normal installation, saves, Titanfall setup and default WiVRn registration were preserved. Testing used a separate Fluorine instance and Wine prefix, without interaction addons or NMC/custom LOD.

## Measured results

RTX 5090; CachyOS Proton 11.0-20261015 with the existing Wine/OpenXR fixes; Monado simulated HMD at 90 Hz, null compositor. DLSS Quality, resolution 200%: 2944×2208 rendered to 5888×4416 per eye. These are individual scene samples, not general performance promises.

| Scene and configuration | Real game FPS | Generated FPS | OpenXR submissions/s |
|---|---:|---:|---:|
| Indoor baseline, RT/FG Off, no new layer | ~53.2 | 0 | ~53.2 |
| Indoor RT On, FG Off, no new layer | ~42.9 | 0 | ~42.9 |
| Indoor shared-image layer, FG On, uncapped | ~87.3 | ~2.6 | ~89.9 |
| Indoor FG On, controlled 45 real FPS | ~44.9 | ~44.9 | ~90.0 |
| Indoor RT + FG, controlled 45 real FPS | ~44.9 | ~45.0 | ~89.9 |
| Outdoor RT On, FG Off, layer present | ~27.9 | 0 | ~27.9 |
| Outdoor RT + FG, uncapped | ~35.3 | ~53.8 | ~89.2 |

Real/generated figures come from the author's presenter counters; submission rates come from independent OpenXR capture/timing instrumentation. Their sample windows differ slightly. The separate FG presenter also changes application pacing: the increase in real FPS is not attributed to interpolated frames.

The controlled indoor 45 FPS FG window had one repeat over 28.9 seconds. The selected combined RT/FG indoor window and outdoor window had zero and one repeats respectively. They reported no generated pictures drawn from a source frame that had already been overwritten. Other windows included startup, loading, debugger pauses or capture stalls and are retained in the evidence rather than presented as steady-state timing. Some startup/transition windows reported generated pictures from overwritten source frames; this prototype does not establish that the author's pacing hazards are eliminated.

Outdoor real-frame latency still matters. Approximately 35 real + 54 generated updates/s is not equivalent to a 90 FPS simulation. The author's reported frame-start-to-finished-picture interval was about 56.5 ms in that outdoor window; this is not measured headset motion-to-photon latency.

## Stereo and lighting evidence

Paired indoor RT Off/On captures have identical recorded head poses and consecutive frames for each eye. The temporary test-session player avatar was hidden for these comparisons because the simulated camera could intersect its body. Its visibility was restored, and no save was written.

RT Off:

![Indoor RT off, both eyes](evidence/author-fg-rt-20261130/school-rt-off.png)

RT On:

![Indoor RT on, both eyes](evidence/author-fg-rt-20261130/school-rt-on.png)

RT counters confirmed thousands of lit eye frames, transferred meshes/textures/lights, final light-upsample/copy work, and no refused jobs in the selected samples. One settled indoor sample reported about 0.50 ms trace and 0.48 ms denoise per eye, ~1.00 ms total helper GPU work per eye. Some earlier timer samples reported zero; those zeros were not treated as actual GPU cost.

The outdoor RT/FG movement capture includes both eyes on consecutive frames 58952 and 58953, changing head poses and changing image pixels. Mean sampled pixel changes were about 2.06/255 for each eye between those frames. This establishes moving output, not absence of all temporal or comfort artifacts.

![Outdoor RT and FG during simulated motion](evidence/author-fg-rt-20261130/bigtown-rt-fg-motion.png)

[Results and capture metadata](evidence/author-fg-rt-20261130/results.json) · [Selected original author counters](evidence/author-fg-rt-20261130/author-counters.txt)

The capture instrumentation's `fg_presented`/`fg_interpolated` flags describe its disabled internal generator. They do not label frames from the separate author FG presenter. Its counters are retained to establish actual generation.

## Physical headset test, 2026-11-30

WiVRn v26.9-129-g04837ba2 from a custom local build, Quest 3 at 120 Hz, RTX 5090, resolution 200%, DLSS Quality. The user confirmed both RT and FG running. The game logged active head tracking, shared eye-image copies, RT/DXR/Ray Reconstruction initialization and applied eye lighting.

One settled FG+RT interval reported **30.1 real + 88.8 generated frames/s**, with 12 repeated pictures over 25.1 seconds. The helper reported 0.57 ms per generated stereo picture and approximately 56.9 ms from game-frame start to finished picture. Those counters are not an end-to-end motion-to-photon measurement. Other scene/loading intervals were slower.

**Unresolved FG limitations:**

- The user reported slightly split edges on visual elements with FG.
- WiVRn's estimated motion-to-photon graph was reported around 200–250 ms without FG and sometimes several thousand ms with FG. This is a user observation; an independent measurement of that much physical display delay has not been established.
- The inspected WiVRn source computes this estimate from tracking request times and sample production times, taking the maximum across requests during its reporting window. It does not directly time the entire rendering/encoding/display chain. Stale tracking data or an excessive requested prediction could inflate the graph; neither has yet been established as the cause here.
- An additional timestamp-only OpenXR diagnostic was built locally. Its unattended run had invalid headset/controller tracking, so it did not provide a valid FG Off/On comparison. That diagnostic is not in this release.

Use FG Off if its image quality or response is worse for you. RT can remain independently enabled. This release adds compatibility for the author's depth/motion reprojection presenter; it is **not NVIDIA DLSS Frame Generation**, and it does not claim to fix these artifacts or latency reports.

The first physical launch failed because it selected the system WiVRn manifest while the running server was a custom build. Selecting that build's matching manifest fixed the connection. For public installations, set `xr_runtime` in `setup.json` to the matching manifest before preparing/applying the Linux setup; preserve its resolved path so relative library paths refer to the correct installation. Do not copy the JSON alone into a different directory.

Selected counters and observations: [headset evidence](evidence/author-fg-rt-20261130/headset-observations.json). WiVRn calculation: [tracking_control.cpp](https://github.com/WiVRn/WiVRn/blob/master/server/driver/tracking_control.cpp). OpenXR timing contract: [xrEndFrame](https://registry.khronos.org/OpenXR/specs/1.1/man/html/xrEndFrame.html).

## Remaining validation

- Resolve the reported FG split edges and high WiVRn latency estimate; measure actual controller response and visual comfort across sessions.
- Rapid rotation, disocclusion, hands, HUD/text and menu transitions in the headset.
- Cold-cache RT startup: the tested helper initialized in about 3.4 seconds with available caches. A separate local experiment had needed a longer timeout; this experiment ships no unvalidated timeout patch.
- Other GPUs, Proton/OpenXR bridges, refresh rates and FSR with FG.

The layer adds GPU image copies and shared-image VRAM allocation. It has no CPU image-transfer path. Disable it and restore Frame Gen Off to return to the established baseline.

The final reviewed build also passed a fresh in-game startup check with actual generated-frame counters: [reviewed-build smoke record](evidence/author-fg-rt-20261130/reviewed-build-smoke.txt).

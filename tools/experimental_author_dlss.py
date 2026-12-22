#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Ethanfel and contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Build an isolated TTWVR 1.1.3/1.1.4/1.1.5/1.1.6/1.1.7/1.1.8/1.1.9/1.2/1.3.4 author-DLSS compatibility candidate.

Accepts only the exact original plugin. Includes bundled-renderer activation,
Wine Vulkan lookup and full-size shared output instead of unavailable direct
headset-image output. --native-fsr adds the independently verified Vulkan FSR
repairs. Requires the launch-scoped opaque-fence DXVK patch as well.
TTWVR 1.3.4 has its own Wine support, including Vulkan FSR; one build serves both
modes and keeps the author's FSR path when Upscaler=FSR is selected at startup.
Never installs or overwrites a DLL; no vendor binaries are distributed.
"""
import argparse
import hashlib
import json
from pathlib import Path

from experimental_ttwvr_renderer import BEFORE, AFTER, LOADER_BEFORE, LOADER_AFTER
from experimental_native_fsr import SOURCE_SHA256, SOURCE_SHA256_114, SOURCE_SHA256_115, SOURCE_SHA256_116, SOURCE_SHA256_117, SOURCE_SHA256_118, SOURCE_SHA256_119, SOURCE_SHA256_120, build as build_native_fsr

# This indirect capability query is a two-byte instruction with no relocation.
# Preserve the later absolute-address store and its existing relocation entry.
CAPABILITY_RVA = 0x520C82
CAPABILITY_OFFSET = 0x520082
CAPABILITY_BEFORE = bytes.fromhex('ffd0')  # call eax: runtime capability getter
CAPABILITY_AFTER = bytes.fromhex('31c0')   # xor eax,eax: use shared output
EXPECTED_COMBINED_SHA256 = 'ee9e2e1b1d2ae120244ca53f033327ee8bad83fb43a7ffa1b79753c17e50270f'
EXPECTED_DLSS_SHA256 = '8384261c4b5fafd90a7fe860ccb7e1e24953a653c2fdbeafb8bd46ab34485f64'


# Exact-build renderer/loader/capability locations; see the versioned audits.
# The capability instructions are outside PE relocation entries.
BUILDS = {
    SOURCE_SHA256_120: (0x5ee85c, 0xdb5df0, 0x603b75,
                        'a965327c208a9cb5e47a8df6476078e72df24ca9c775f21574d390007e0c16e4',
                        '1b208884eacb75c316357a6fca572d2670a6a596e63fe7a32bf8d9e4d79162d6'),
    SOURCE_SHA256_119: (0x5c3dbc, 0xd5c1e0, 0x5d85e5,
                        '312423a1d4c8cef7ad0255b1b8d7ba0a4e66096813097dc3885d1e35e503413c',
                        'b5340e6c569d4105ea5af8bdb17b4581f0f7dafc0c53dccd5ad91175f0b7027b'),
    SOURCE_SHA256_118: (0x5bde8c, 0xcd13e0, 0x5ceab2,
                        'ec33def19bafa1ef753a2a33c2509af9948dfa58952cd79ab81c9cb209c8a40c',
                        '5262d92f1e64a5374a702dffd8b779285c49e49091d9582a8fbd5cade3d99805'),
    SOURCE_SHA256_117: (0x59ae8c, 0xad6a00, 0x5a6dd2,
                        'ae2159a0ab9158c90c1016e2c0580c625f28f0c93927ff9a8b7609ec7904164c',
                        'ae7dc0d7ba94651af0ccd729122f623d3dbdf0b85c6c787838c04bbc721135d6'),
    SOURCE_SHA256_116: (0x58388c, 0xabaf70, 0x58f9b2,
                        '67fbe92416420840763c0264d697e42826661f6e77685f28856c633a71766ff9',
                        '63712922499b2155a3d2c6f54abbdfc1eaf95d08712b937c6276d6a8ae0d774d'),
    SOURCE_SHA256_115: (0x550b4c, 0xa83870, 0x55cc72,
                        '19a09590e5a76ca8d93394180ff320561a7390a292d36b9021dd2184ea12d5d1',
                        '78dddb7294cca8b21bc9cec6bf8950c956d536946bb9520cca8cbe4b9d48a48a'),
    SOURCE_SHA256: (0x513f2c, 0xa3df70, CAPABILITY_OFFSET,
                    EXPECTED_DLSS_SHA256, EXPECTED_COMBINED_SHA256),
    SOURCE_SHA256_114: (0x52618c, 0xa51fd0, 0x5322e2,
                        'd35cc677ea792bbfbb21936656cfdb2d4bc023a1a4e757b79eb8cb31a2e00616',
                        'e54dccb5e29e1361d36dd9f9a7ee23294b07663f29690cabbaff7168cbd62413'),
}


# 1.3.4 looks up winevulkan.dll and builds Vulkan FSR in the game under Wine.
# File offset, original bytes, replacement; relocated address fields keep their place.
SOURCE_SHA256_134 = '06987f465a103dece6ea6664d0e2888df1818ae4f8ec6a042122d217c132820b'
PATCHED_SHA256_134 = 'd2276b6b7f96e3ce0e0c55a3fd88a82c440ec039c1bba33f52ecf5c677e80a6d'
PATCHES_134 = (
    # Load the bundled renderer although Proton's d3d9 is DXVK as well.
    (0x3d8eaa, '0f8512010000', '909090909090'),
    # Take the author's Wine path for FSR only. DLSS uses the helper process and
    # the three shared pictures of the Windows path.
    (0x3ff7e5, 'e81600f1ff84c0743cc6059c41d21101c705e828d21102000000',
               '48909090909090909090a29c41d2119090a37004db1085c0742b'),
    # Full-size shared output instead of direct headset images.
    (0x3ff83c, 'ffd0', '31c0'),
)
BUILDS[SOURCE_SHA256_134] = PATCHES_134


def build(original, native_fsr=False):
    digest = hashlib.sha256(original).hexdigest()
    if digest not in BUILDS:
        raise ValueError('need the exact original TTWVR 1.1.3, 1.1.4, 1.1.5, 1.1.6, 1.1.7, 1.1.8, 1.1.9, 1.2 or 1.3.4 plugin')
    if digest == SOURCE_SHA256_134:
        result = bytearray(original)
        for offset, old, new in PATCHES_134:
            old, new = bytes.fromhex(old), bytes.fromhex(new)
            if len(old) != len(new) or result[offset:offset+len(old)] != old:
                raise ValueError('unexpected TTWVR 1.3.4 bytes')
            result[offset:offset+len(old)] = new
        if hashlib.sha256(result).hexdigest() != PATCHED_SHA256_134:
            raise ValueError('unexpected output hash')
        return result
    renderer, loader, capability, dlss_hash, combined_hash = BUILDS[digest]
    if native_fsr:
        result = build_native_fsr(original)
    else:
        result = bytearray(original)
        for offset, old, new in ((renderer, BEFORE, AFTER),
                                 (loader, LOADER_BEFORE, LOADER_AFTER)):
            if result[offset:offset+len(old)] != old:
                raise ValueError('unexpected renderer/loader bytes')
            result[offset:offset+len(old)] = new
    if result[capability:capability+2] != CAPABILITY_BEFORE:
        raise ValueError('unexpected direct-output capability instruction')
    result[capability:capability+2] = CAPABILITY_AFTER
    expected = combined_hash if native_fsr else dlss_hash
    if hashlib.sha256(result).hexdigest() != expected:
        raise ValueError('unexpected output hash')
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--native-fsr', action='store_true')
    args = ap.parse_args()
    try:
        original = args.source.read_bytes()
        result = build(original, args.native_fsr)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as stream:
            stream.write(result)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    print(json.dumps(dict(status='experimental; isolated launch only',
        source_sha256=hashlib.sha256(original).hexdigest(),
        patched_sha256=hashlib.sha256(result).hexdigest(),
        changed_bytes=sum(a != b for a, b in zip(original, result)),
        native_fsr=args.native_fsr, shared_output=True,
        opaque_fence_fix_required=True), indent=2))


if __name__ == '__main__':
    main()

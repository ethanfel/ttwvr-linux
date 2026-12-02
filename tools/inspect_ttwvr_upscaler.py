#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Ethanfel and contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Read TTWVR 1.1.3/1.1.4/1.1.5/1.1.6/1.1.7/1.1.8/1.1.9/1.2 upscaler counters from a specified Linux/Wine process.

Read-only diagnostic. These are the original status-panel counters, not proof
of valid or fresh pixels. Capture both eyes and test motion separately.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct

SUPPORTED = {
    "8384261c4b5fafd90a7fe860ccb7e1e24953a653c2fdbeafb8bd46ab34485f64",
    "ee9e2e1b1d2ae120244ca53f033327ee8bad83fb43a7ffa1b79753c17e50270f",
    "f8a8eb95070eaaee0041fd8901f69e1150abea3cf8115ac7206c24a153c2dedf",
    "4c45d6e5adb5da76dd3d08bf0639d360761d3dc50d891ea0bd19b51e4fb006a0",
    "b82d341690cf0068b561803dca22a4ac07ea8042e6437c68f3ab9a85fcd16530",
}
# 1.1.4 status formatter and resource-state instructions independently reviewed.
BUILD_114 = {'7eb72860d209d9b9bdd774607220ee63323367aa9fa525f6eb1b23184f30f91e', 'd35cc677ea792bbfbb21936656cfdb2d4bc023a1a4e757b79eb8cb31a2e00616', 'e54dccb5e29e1361d36dd9f9a7ee23294b07663f29690cabbaff7168cbd62413', '216e74fae62df07f7b1cea9857097288f1d946b510b5d6bb26effb368efcf127'}
# 1.1.5 status/resource references retain their layout at the new global base.
BUILD_115 = {'19a09590e5a76ca8d93394180ff320561a7390a292d36b9021dd2184ea12d5d1', '78dddb7294cca8b21bc9cec6bf8950c956d536946bb9520cca8cbe4b9d48a48a', 'e14567bc1c7d183130f902f9489b8cffe6269de06eea0d79bf8d1d3098c595b1', '4c6b2d9cccf0adffd3376a4a7eadffccc5f32c90537922064c35c2bf3c65dfdf'}
# 1.1.6 status fields verified by relocated instruction references.
BUILD_116 = {'67fbe92416420840763c0264d697e42826661f6e77685f28856c633a71766ff9', '63712922499b2155a3d2c6f54abbdfc1eaf95d08712b937c6276d6a8ae0d774d', '676edd310b3f7f24be0da3b1ff139b98b89ab2a1d3c4b8cb53381f83825d9a6c', '503266c4f4c2350b357c8c15021d8bde28973254745d9302b8e3cfde66489a27'}
# 1.1.7 status/resource globals verified independently from instruction references.
BUILD_117 = {'ae7dc0d7ba94651af0ccd729122f623d3dbdf0b85c6c787838c04bbc721135d6', '007ac7d466281a032e6b2ceb475dca361f0a7451539aba782a95540592a289bd', '119a085a5b0101f0618b8e076a421b4b89e30d72d9b6eae874f4e5af7bd3fb27', 'ae2159a0ab9158c90c1016e2c0580c625f28f0c93927ff9a8b7609ec7904164c'}
# 1.1.8 globals are mapped individually; there is no uniform shift.
BUILD_118 = {'ec59aa4b8eb143dad7b0950415aa6b94020d66034749141aafc65cd56d370b39', 'ec33def19bafa1ef753a2a33c2509af9948dfa58952cd79ab81c9cb209c8a40c', '5262d92f1e64a5374a702dffd8b779285c49e49091d9582a8fbd5cade3d99805', '34a4e692927e331e317be993e5a73c17695634a5442e7f85bd9b3ce547c7ff0d'}
RVA_118 = {26838960: 30795608,
 26838961: 30795609,
 26838964: 30795612,
 26838968: 30795616,
 26838972: 30795620,
 26838976: 30795624,
 26839080: 30795728,
 26839088: 30795736,
 26839089: 30795737,
 26840658: 30797522,
 27043008: 30999888,
 27043012: 30999892,
 27043016: 30999896,
 27043020: 30999900,
 27043024: 30999904,
 27043080: 30999960,
 27043844: 31001496,
 27044360: 31001500,
 27044364: 31001520,
 27044384: 31001524,
 27185900: 31145644,
 27186756: 31146500,
 28445720: 32405464}
# 1.1.9 globals independently mapped from instruction references.
BUILD_119 = {'3e9b583ac65dfbfe17b1d01ab4275ac2c79ca0fdcdeeb3b7ab467c9bd8784554', 'b5340e6c569d4105ea5af8bdb17b4581f0f7dafc0c53dccd5ad91175f0b7027b', '312423a1d4c8cef7ad0255b1b8d7ba0a4e66096813097dc3885d1e35e503413c', '1cffc5d2387d9745cfb5fd52512071bb5b58533e39be7d79ca3a5813d876624d'}
RVA_119 = {26838960: 31379992,
 26838961: 31379993,
 26838964: 31379996,
 26838968: 31380000,
 26838972: 31380004,
 26838976: 31380008,
 26839080: 31380112,
 26839088: 31380120,
 26839089: 31380121,
 26840658: 31381906,
 27043008: 31584288,
 27043012: 31584292,
 27043016: 31584296,
 27043020: 31584300,
 27043024: 31584304,
 27043080: 31584360,
 27043844: 31590632,
 27044360: 31590636,
 27044364: 31590656,
 27044384: 31590660,
 27185900: 31730748,
 27186756: 31731604,
 28445720: 32990568}
# 1.2 state verified from multiple instruction references; see the versioned audit.
BUILD_120 = {'a5198b0e839f2f718407415bac67b744e5d5ea930680bb218e680efabab1f6f4', '31625212d1d9e9a70f427d18435bdc1cf38b7f7c6c5079795f9b21b3fdfc6950', 'a965327c208a9cb5e47a8df6476078e72df24ca9c775f21574d390007e0c16e4', '1b208884eacb75c316357a6fca572d2670a6a596e63fe7a32bf8d9e4d79162d6'}
RVA_120 = {26838960: 31761120,
 26838961: 31761121,
 26838964: 31761124,
 26838968: 31761128,
 26838972: 31761132,
 26838976: 31761136,
 26839080: 31761240,
 26839088: 31761248,
 26839089: 31761249,
 26840658: 31763034,
 27043008: 31965416,
 27043012: 31965420,
 27043016: 31965424,
 27043020: 31965428,
 27043024: 31965432,
 27043080: 31965488,
 27043844: 31971760,
 27044360: 31971764,
 27044364: 31971784,
 27044384: 31971788,
 27185900: 32118108,
 27186756: 32118964,
 28445720: 33377928}
SUPPORTED |= BUILD_114 | BUILD_115 | BUILD_116 | BUILD_117 | BUILD_118 | BUILD_119 | BUILD_120
# Independently checked against the supplied 1.1.3 status formatter.
COUNTERS = {
    "render_width": 0x19987B4, "render_height": 0x19987B8,
    "output_width": 0x19987BC, "output_height": 0x19987C0,
    "posted": 0x19CA4C0, "shown": 0x19CA4C4,
    "not_produced": 0x19CA4C8, "slot_busy": 0x19CA4CC,
    "resets": 0x19CA4D0, "worker_posts": 0x19CA804,
    "legacy_posts": 0x19CAA08, "ready_when_shown": 0x19CAA0C,
    "show_checks": 0x19CAA20,
    "upscaler": 0x1998828,
    "native_fsr_frames_since_status_reset": 0x19ED644,
}


def inspect(pid):
    proc = Path("/proc") / str(pid)
    command = (proc / "cmdline").read_bytes().split(b"\0")[0].lower()
    if not command.endswith(b"falloutnv.exe"):
        raise ValueError("PID is not FalloutNV.exe")
    mappings = [line.split(maxsplit=5) for line in
                (proc / "maps").read_text().splitlines()]
    candidates = [row for row in mappings if len(row) == 6
                  and row[5].endswith("/TTWVR.dll") and int(row[2], 16) == 0]
    if len(candidates) != 1:
        raise ValueError("expected exactly one mapped TTWVR.dll image base")
    mapping = candidates[0]
    base = int(mapping[0].split("-")[0], 16)
    # Read through the process namespace, including launch-scoped overlays.
    dll = proc / "root" / mapping[5].lstrip("/")
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    if digest not in SUPPORTED:
        raise ValueError("unsupported mapped DLL hash; refusing unverified offsets")
    shift = 0x1acd38 if digest in BUILD_117 else 0x18a238 if digest in BUILD_116 else 0x13e200 if digest in BUILD_115 else 0x64978 if digest in BUILD_114 else 0
    fd = os.open(proc / "mem", os.O_RDONLY)
    try:
        def read(rva, size):
            data = os.pread(fd, size, base + (RVA_120[rva] if digest in BUILD_120 else RVA_119[rva] if digest in BUILD_119 else RVA_118[rva] if digest in BUILD_118 else rva + shift))
            if len(data) != size:
                raise ValueError("short process-memory read")
            return data
        result = {name: struct.unpack("<I", read(rva, 4))[0]
                  for name, rva in COUNTERS.items()}
        result["helper_mode_label"] = read(0x19CA508, 96).split(b"\0")[0].decode(errors="replace")
        result["copy_refused"] = bool(read(0x1998E52, 1)[0])
        for name, rva in (("direct_output_capability", 0x19987B1),
                          ("direct_output_active", 0x19987B0),
                          ("native_fsr_enabled", 0x1998830),
                          ("native_fsr_failed", 0x1998831),
                          ("native_fsr_initialized", 0x19ED2EC),
                          ("fsr_fp16_allowed", 0x1B20C18)):
            result[name] = bool(read(rva, 1)[0])
        result["native_fsr_active"] = (result["upscaler"] == 2
            and result["native_fsr_enabled"] and not result["native_fsr_failed"])
    finally:
        os.close(fd)
    return {"pid": pid, "ttwvr_sha256": digest,
            "notice": "non-atomic status counters; pixels require separate validation",
            **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pid", type=int)
    args = parser.parse_args()
    if args.pid <= 0:
        parser.error("PID must be positive")
    try:
        result = inspect(args.pid)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

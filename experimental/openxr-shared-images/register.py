#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Opt-in registration in one stopped Wine prefix; does not change runtime selection."""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import struct
from pathlib import Path


def register(prefix, layer_dir, disable=False, dry_run=False):
    prefix = prefix.resolve(strict=True)
    layer_dir = layer_dir.resolve(strict=True)
    system = prefix / 'system.reg'
    manifest = layer_dir / 'XR_APILAYER_TTWVR_shared_images.json'
    dll = layer_dir / 'TTWVRSharedImages.dll'
    if system.is_symlink() or not system.is_file():
        raise ValueError('Expected a regular system.reg in the selected Wine prefix')
    data = dll.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    if data[:2] != b'MZ' or data[pe:pe+4] != b'PE\0\0' or struct.unpack_from('<H', data, pe+4)[0] != 0x14c:
        raise ValueError('The layer must be a 32-bit Windows DLL')
    m = json.loads(manifest.read_text())['api_layer']
    if m['name'] != 'XR_APILAYER_TTWVR_shared_images':
        raise ValueError('Unexpected layer manifest')
    # Wine rewrites its registry while active. Refuse rather than race that write.
    for proc in Path('/proc').glob('[0-9]*'):
        if proc.name == str(os.getpid()):
            continue
        try:
            entries = (proc/'environ').read_bytes().split(b'\0')
            env = dict(x.split(b'=', 1) for x in entries if b'=' in x)
            if env.get(b'WINEPREFIX') == os.fsencode(prefix):
                raise RuntimeError(f'The selected prefix is in use by PID {proc.name}; close it first')
            if env.get(b'STEAM_COMPAT_DATA_PATH') == os.fsencode(prefix.parent):
                raise RuntimeError(f'The selected prefix is in use by PID {proc.name}; close it first')
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            pass
    original = system.read_bytes()
    text = original.decode('utf-8')
    if '#arch=win64' in text:
        section = r'[Software\\Wow6432Node\\Khronos\\OpenXR\\1\\ApiLayers\\Implicit]'
    elif '#arch=win32' in text:
        section = r'[Software\\Khronos\\OpenXR\\1\\ApiLayers\\Implicit]'
    else:
        raise ValueError('Unrecognized Wine prefix architecture')
    windows_path = 'Z:' + str(manifest).replace('/', '\\')
    name = '"' + windows_path.replace('\\', '\\\\').replace('"', '\\"') + '"'
    entry = name + '=dword:' + ('00000001' if disable else '00000000')
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.startswith(section)), None)
    if start is None:
        updated = text.rstrip('\n') + '\n\n' + section + '\n' + entry + '\n'
    else:
        end = next((i for i in range(start+1, len(lines)) if lines[i].startswith('[')), len(lines))
        # Change only this exact layer path; leave other OpenXR entries intact.
        inside = [line for line in lines[start+1:end] if not line.startswith(name+'=')]
        updated = ''.join(lines[:start+1] + [entry+'\n'] + inside + lines[end:])
    result = {'prefix': str(prefix), 'manifest': str(manifest), 'disabled': disable,
              'dry_run': dry_run, 'changed': updated.encode() != original,
              'dll_sha256': hashlib.sha256(data).hexdigest()}
    if result['changed'] and not dry_run:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        backup = system.with_name('system.reg.before-ttwvr-shared-images-'+stamp)
        shutil.copy2(system, backup)
        temporary = system.with_name('system.reg.ttwvr-shared-images.tmp')
        try:
            with temporary.open('xb') as f:
                f.write(updated.encode()); f.flush(); os.fsync(f.fileno())
            shutil.copymode(system, temporary)
            os.replace(temporary, system)
        finally:
            temporary.unlink(missing_ok=True)
        result['backup'] = str(backup)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix', type=Path, required=True)
    p.add_argument('--layer-dir', type=Path, required=True)
    p.add_argument('--disable', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args()
    print(json.dumps(register(a.prefix, a.layer_dir, a.disable, a.dry_run), indent=2))


if __name__ == '__main__':
    main()

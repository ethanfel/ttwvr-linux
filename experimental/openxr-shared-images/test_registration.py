#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exercise registry preservation, idempotency, disable and active-prefix refusal."""
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location('registration', Path(__file__).with_name('register.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with tempfile.TemporaryDirectory(prefix='ttwvr-shared-registration-') as name:
    root = Path(name)
    layer = root/'layer with spaces'
    layer.mkdir()
    pe = bytearray(256)
    pe[:2] = b'MZ'; struct.pack_into('<I', pe, 0x3c, 64)
    pe[64:68] = b'PE\0\0'; struct.pack_into('<H', pe, 68, 0x14c)
    (layer/'TTWVRSharedImages.dll').write_bytes(pe)
    (layer/'XR_APILAYER_TTWVR_shared_images.json').write_text(json.dumps({'api_layer': {'name':'XR_APILAYER_TTWVR_shared_images'}}))
    for arch in ['win32', 'win64']:
        prefix = root/arch; prefix.mkdir()
        original = 'WINE REGISTRY Version 2\n#arch='+arch+'\n\n[Software\\\\KeepMe] 123\n"value"="preserved"\n'
        registry = prefix/'system.reg'; registry.write_text(original)
        plan = module.register(prefix, layer, dry_run=True)
        assert plan['changed'] and registry.read_text() == original
        applied = module.register(prefix, layer)
        assert Path(applied['backup']).read_text() == original
        registered = registry.read_text()
        assert '[Software\\\\KeepMe] 123\n"value"="preserved"' in registered
        expected = r'[Software\\Wow6432Node\\Khronos\\OpenXR\\1\\ApiLayers\\Implicit]' if arch=='win64' else r'[Software\\Khronos\\OpenXR\\1\\ApiLayers\\Implicit]'
        assert registered.count(expected)==1
        assert not module.register(prefix, layer)['changed']
        module.register(prefix, layer, disable=True)
        assert registry.read_text().count('=dword:00000001')==1
        module.register(prefix, layer)
        assert registry.read_text()==registered
        child = subprocess.Popen([sys.executable,'-c','import sys; sys.stdin.readline()'],stdin=subprocess.PIPE,env={**os.environ,'WINEPREFIX':str(prefix)})
        try:
            time.sleep(.1)
            try:
                module.register(prefix, layer, disable=True)
            except RuntimeError as error:
                assert 'in use' in str(error)
            else:
                raise AssertionError('Active prefix was not refused')
            assert registry.read_text()==registered
        finally:
            child.communicate(b'\n',timeout=5)
print('PASS: win32/win64 registration, dry run, exact preservation, backups, idempotency, disable, active-prefix refusal')

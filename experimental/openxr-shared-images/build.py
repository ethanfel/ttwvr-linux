#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Build the opt-in 32-bit OpenXR shared-image layer; installs nothing."""
import argparse, hashlib, json, os, subprocess, tempfile
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--headers', type=Path, default=Path('/usr/include/openxr'))
    p.add_argument('--compiler', default='i686-w64-mingw32-g++')
    a=p.parse_args(); out=a.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    target=out/'TTWVRSharedImages.dll'
    for proc in Path('/proc').glob('[0-9]*/maps'):
        try:
            if str(target) in proc.read_text():
                p.error('Close the process using the existing layer before replacing it.')
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            pass
    if not (a.headers/'openxr_loader_negotiation.h').is_file():
        p.error('OpenXR development headers, including loader negotiation, are required.')
    with tempfile.TemporaryDirectory(prefix='.shared-images-build-',dir=out) as temp:
        dll=Path(temp)/target.name
        subprocess.run([a.compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-static',
                        '-I'+str(a.headers),str(Path(__file__).with_name('Layer.cpp')),
                        '-o',str(dll),'-ld3d11','-ldxgi','-ldxguid','-Wl,--kill-at'],check=True)
        os.replace(dll,target)
    manifest={'file_format_version':'1.0.0','api_layer':{
        'name':'XR_APILAYER_TTWVR_shared_images','library_path':'.\\TTWVRSharedImages.dll',
        'api_version':'1.0','implementation_version':'1',
        'description':'Experimental TTWVR shared GPU swapchain images for Proton',
        'enable_environment':'TTWVR_SHARED_IMAGES','disable_environment':'DISABLE_TTWVR_SHARED_IMAGES'}}
    (out/'XR_APILAYER_TTWVR_shared_images.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'dll':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest()},indent=2))
if __name__=='__main__':main()

"""Local animation validation/import. No network and no arbitrary paths in saved state."""
from pathlib import Path
import json
import math
import re
import shutil
import struct
import tempfile
import uuid

FRAME_SIZE=(240,166)
MAX_FRAMES=240
MAX_FRAME_BYTES=1024*1024
MAX_TOTAL_BYTES=40*1024*1024
BUILTIN=Path(__file__).resolve().parent/'assets'/'buddy_loop'

def _read_json(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>65536:
        raise ValueError(f'Missing or oversized {path.name}.')
    return json.loads(path.read_text(encoding='utf8'))

def _check_png(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Frames must be regular local PNG files (no symlinks).')
    size=path.stat().st_size
    if not 33<=size<=MAX_FRAME_BYTES:
        raise ValueError('Each PNG frame must be smaller than 1 MB.')
    with path.open('rb') as f:header=f.read(29)
    if (header[:8]!=b'\x89PNG\r\n\x1a\n' or header[8:12]!=b'\0\0\0\r' or header[12:16]!=b'IHDR'
        or len(header)!=29 or struct.unpack('>II',header[16:24])!=FRAME_SIZE
        or header[24]!=8 or header[25]!=6):
        raise ValueError('Each frame must be a 240 × 166 8-bit RGBA PNG.')
    return size

def validate_loop(folder):
    folder=Path(folder)
    if str(folder).startswith(('//','\\\\')) or folder.is_symlink() or not folder.is_dir():
        raise ValueError('Choose a regular local animation folder.')
    paths=sorted(folder.glob('frame-*.png'))
    if not 1<=len(paths)<=MAX_FRAMES:
        raise ValueError('Choose between 1 and 240 animation frames.')
    expected=[f'frame-{i+1:03}.png' for i in range(len(paths))]
    if [p.name for p in paths]!=expected:
        raise ValueError('Name frames consecutively frame-001.png, frame-002.png, etc.')
    if sum(_check_png(p) for p in paths)>MAX_TOTAL_BYTES:
        raise ValueError('Animation frames exceed the 40 MB limit.')
    anchors=_read_json(folder/'anchors.json')
    heads=_read_json(folder/'head-anchors.json')
    def coord(n,limit):
        return isinstance(n,(int,float)) and not isinstance(n,bool) and math.isfinite(n) and 0<=n<limit
    if not isinstance(anchors,list) or len(anchors)!=len(paths) or not all(coord(x,240) for x in anchors):
        raise ValueError('anchors.json must contain one thread x-coordinate per frame (0–239).')
    if not isinstance(heads,list) or len(heads)!=len(paths) or not all(
        isinstance(point,list) and len(point)==2 and coord(point[0],240) and coord(point[1],166) for point in heads):
        raise ValueError('head-anchors.json must contain an [x,y] within each frame.')
    return paths,anchors,heads

def saved_loop(storage, name):
    """Resolve only an app-created child name, not an arbitrary saved path."""
    if not isinstance(name,str) or not re.fullmatch(r'animation-[0-9a-f]{32}',name):
        return None
    path=Path(storage)/name
    return path if path.is_dir() and not path.is_symlink() else None

def import_local_loop(source,storage):
    """Validate/copy only required frame + metadata files into a private new folder."""
    paths,_,_=validate_loop(source)
    source=Path(source);storage=Path(storage)
    storage.mkdir(parents=True,exist_ok=True)
    name='animation-'+uuid.uuid4().hex
    staged=Path(tempfile.mkdtemp(prefix='pending-',dir=storage))
    target=storage/name
    try:
        for item in paths+[source/'anchors.json',source/'head-anchors.json']:
            shutil.copyfile(item,staged/item.name)
        validate_loop(staged)
        staged.rename(target)
        return name
    finally:
        if staged.exists():shutil.rmtree(staged)

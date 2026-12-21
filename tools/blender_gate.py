"""Blender provenance check for artwork and automated builds (Python 3.10+).

Default: verify the recorded Blender pass, without opening assets or downloading anything.
--record: inspect trusted sources using the official bpy Python package in a fresh
background interpreter. This is not a replacement for host or manufacturing tests.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile

POLICY = '.blender-pass'
MANIFEST = POLICY + '/manifest.json'
RECEIPT = POLICY + '/receipt.json'
MESH = {'.blend', '.glb', '.gltf', '.obj', '.stl', '.fbx', '.ply', '.dae',
        '.usd', '.usdc', '.usda', '.usdz', '.3mf', '.3ds', '.abc', '.vrm'}
CAD = {'.step', '.stp', '.iges', '.igs', '.sldprt', '.sldasm', '.f3d', '.fcstd'}
TEXT = {'.js', '.mjs', '.ts', '.tsx', '.cs', '.py', '.html', '.obj', '.mtl', '.json', '.gltf'}
IGNORE = {'.git', '.venv', 'node_modules', '__pycache__', '.gradle', '.cache', '.tox'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inside(root, name):
    require(isinstance(name, str) and name and '\\' not in name, 'Use project-relative paths')
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and ':' not in name and str(path) == name,
            'Unsafe or ambiguous path: ' + name)
    file = root / path
    require(file.is_file() and not file.is_symlink() and file.resolve().is_relative_to(root),
            'Missing or external file: ' + name)
    return file


def line_text(path, data):
    """Normalize portable text exports, never binary vertex records or STEP archives."""
    suffix = path.suffix.lower()
    if suffix in TEXT:
        return True
    if suffix not in {'.step', '.stp', '.iges', '.igs', '.stl'} or b'\0' in data:
        return False
    if suffix != '.stl':
        return not data.startswith(b'PK\x03\x04')
    if len(data) >= 84 and len(data) == 84 + 50 * int.from_bytes(data[80:84], 'little'):
        return False  # STL headers can start with the text 'solid' even in a binary file.
    lines = data.strip().lower()
    return lines.startswith(b'solid') and b'facet normal' in lines and b'endsolid' in lines


def digest(file):
    content = file.read_bytes()
    require(len(content) > 0, 'Empty file: ' + file.name)
    require(not content.startswith(b'version https://git-lfs.github.com/spec/v1'),
            'Fetch actual LFS data: ' + file.name)
    if line_text(file, content):
        content = content.replace(b'\r\n', b'\n')
    return hashlib.sha256(content).hexdigest()


SOURCE_EXT = {'.js', '.ts', '.jsm', '.jsx', '.tsx', '.mjs', '.py', '.cs'}
SOURCE_MARK = re.compile(r'(?:\b(?:THREE|T)\.(?:Mesh|Scene|Group|[A-Za-z]+Geometry)\b|\bbpy\.(?:ops|data|context)\b|\b(?:MeshRenderer|MeshFilter)\b)')


def scene_code(root, scopes):
    found = set()
    for scope in scopes:
        area = (root / scope).resolve()
        require(area.is_relative_to(root), 'Invalid script scope')
        for folder, dirs, files in os.walk(area):
            dirs[:] = [part for part in dirs if part not in IGNORE | {'vendor', 'dist', 'build', 'out', 'Library', 'Temp'}]
            for filename in files:
                path = Path(folder) / filename
                if path.is_symlink() or path.suffix.lower() not in SOURCE_EXT or filename.endswith('.min.js'):
                    continue
                name = path.relative_to(root).as_posix()
                if name == 'tools/blender_gate.py':
                    continue
                if SOURCE_MARK.search(path.read_text(encoding='utf-8', errors='replace')):
                    found.add(name)
    return found


def inventory(root):
    found = set()
    if (root / '.git').exists():
        # A sparse checkout must not make a tracked model disappear from this check.
        tracked = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z'])
        for raw in tracked.split(b'\0'):
            name = raw.decode('utf-8')
            if PurePosixPath(name).suffix.lower() in MESH | CAD:
                found.add(name)
    for folder, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if name not in IGNORE]
        for base in files:
            if Path(base).suffix.lower() in MESH | CAD:
                found.add((Path(folder) / base).relative_to(root).as_posix())
    return found


def collect(root):
    config = json.loads(inside(root, MANIFEST).read_text(encoding='utf-8-sig'))
    require(config['version'] == 1, 'Unexpected manifest version')
    sources, imports = config['scenes'], config['imports']
    require(sources or imports, 'Nothing registered for Blender')
    inputs, inspections = {MANIFEST}, {}
    for entry in sources:
        source = entry['source']
        require(source.lower().endswith('.blend'), 'A native Blender source is required: ' + source)
        require(source not in inspections, 'Duplicate source: ' + source)
        inspections[source] = entry
        inputs.add(source)
        for name in entry['products']:
            require(name not in inputs, 'Duplicate source/product: ' + name)
            inputs.add(name)
            if PurePosixPath(name).suffix.lower() in MESH:
                require(not name.lower().endswith('.blend'), 'Declare each native scene under scenes')
                inspections[name] = {}
    for ref in imports:
        name = ref['file']
        require(ref.get('role') and name not in inputs, 'Identify each existing import: ' + name)
        require(PurePosixPath(name).suffix.lower() in MESH - {'.blend'}, 'Not an import: ' + name)
        inputs.add(name)
        inspections[name] = {}
        if ref.get('cad'):
            require(PurePosixPath(ref['cad']).suffix.lower() in CAD, 'Expected a native CAD reference')
            inputs.add(ref['cad'])
    for duplicate, original in config.get('cad_aliases', {}).items():
        require(original in inputs and PurePosixPath(original).suffix.lower() in CAD,
                'Unlinked CAD alias: ' + duplicate)
        require(digest(inside(root, duplicate)) == digest(inside(root, original)),
                'CAD copies differ: ' + duplicate)
        inputs.add(duplicate)
    for name in config.get('watch', []):
        require(PurePosixPath(name).suffix.lower() not in MESH | CAD, 'Declare a model, not a watch: ' + name)
        inputs.add(name)
    detected = inventory(root) | scene_code(root, config.get('script_scopes', ['.']))
    unknown = detected - inputs
    require(not unknown, 'Unregistered 3D files or generators: ' + ', '.join(sorted(unknown)[:12]))
    hashes = {name: digest(inside(root, name)) for name in sorted(inputs)}
    return hashes, inspections


def inspect_art(bpy, path, spec):
    import numpy as np
    ext = path.suffix.lower()
    if ext == '.blend':
        status = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    else:
        # Import in disposable process memory only; never save over authored or vendor files.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        actions = {
            '.glb': bpy.ops.import_scene.gltf, '.gltf': bpy.ops.import_scene.gltf,
            '.obj': bpy.ops.wm.obj_import, '.stl': bpy.ops.wm.stl_import,
            '.ply': bpy.ops.wm.ply_import, '.fbx': bpy.ops.import_scene.fbx,
            '.usd': bpy.ops.wm.usd_import, '.usdc': bpy.ops.wm.usd_import,
            '.usda': bpy.ops.wm.usd_import, '.usdz': bpy.ops.wm.usd_import,
        }
        require(ext in actions, 'An approved Blender import path is needed for ' + ext)
        status = actions[ext](filepath=str(path))
    require('FINISHED' in status, 'Blender failed to read ' + path.name)
    scene = bpy.context.scene
    objects = [obj for obj in scene.objects if obj.type == 'MESH' and len(obj.data.polygons)]
    require(objects, 'No polygon mesh in ' + path.name)
    triangles = 0
    verts = 0
    for obj in objects:
        mesh = obj.data
        coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get('co', coords)
        require(np.isfinite(coords).all() and np.isfinite(np.array(obj.matrix_world)).all(),
                'Invalid geometry in ' + path.name)
        triangles += len(mesh.loop_triangles)
        verts += len(mesh.vertices)
    require(verts >= 3 and triangles > 0, 'Empty geometry: ' + path.name)
    missing = [item.name for item in bpy.data.images
               if item.source == 'FILE' and item.filepath and not item.packed_file
               and not Path(bpy.path.abspath(item.filepath)).is_file()]
    require(not missing, 'Missing images in ' + path.name + ': ' + str(missing[:2]))
    proof = {'mesh_objects': len(objects), 'vertices': verts, 'triangles': triangles}
    if 'animation' in spec:
        clip = spec['animation']
        fps = scene.render.fps / scene.render.fps_base
        require((scene.frame_start, scene.frame_end) == (clip['start'], clip['end'])
                and math.isclose(fps, clip['fps']) and scene.camera is not None,
                'Camera, frame range or FPS changed: ' + path.name)
        require(len(bpy.data.actions) or any(obj.animation_data for obj in scene.objects),
                'Animation has no actions or drivers: ' + path.name)
        proof['animation'] = {'start': scene.frame_start, 'end': scene.frame_end, 'fps': fps}
    return proof


def record(root):
    # Use only on a trusted checkout. CI checks receipts; it never runs project scripts inside Blender.
    import bpy
    require(bpy.app.background and not bpy.data.filepath and not bpy.data.is_dirty,
            'Record in a new background bpy interpreter, not a running editor')
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    hashes, jobs = collect(root)
    results = {}
    for name, spec in sorted(jobs.items()):
        print('Inspecting', name, flush=True)
        results[name] = inspect_art(bpy, inside(root, name), spec)
    require(collect(root)[0] == hashes, 'Files changed during inspection')
    result = {'schema': 1, 'blender': bpy.app.version_string, 'inputs': hashes, 'opened': results}
    dest = root / RECEIPT
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=dest.parent, delete=False) as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write('\n')
    os.replace(f.name, dest)
    verify(root)


def verify(root):
    hashes, jobs = collect(root)
    receipt = json.loads(inside(root, RECEIPT).read_text(encoding='utf-8-sig'))
    require(receipt.get('schema') == 1 and receipt.get('blender'), 'Invalid Blender receipt')
    changed = [name for name in sorted(set(hashes) | set(receipt['inputs']))
               if hashes.get(name) != receipt['inputs'].get(name)]
    require(not changed, 'Missing or stale Blender pass: ' + ', '.join(changed[:10]))
    require(set(receipt['opened']) == set(jobs), 'Asset coverage changed')
    for name, spec in jobs.items():
        row = receipt['opened'][name]
        require(row['mesh_objects'] > 0 and row['vertices'] >= 3 and row['triangles'] > 0,
                'No usable Blender mesh: ' + name)
        if 'animation' in spec:
            require(row.get('animation') == spec['animation'], 'Animation proof missing: ' + name)
    print('PASS:', len(jobs), 'Blender checks;', len(hashes), 'locked inputs; Blender', receipt['blender'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--record', action='store_true', help='Fresh Blender inspection; trusted local assets only')
    args = parser.parse_args()
    try:
        (record if args.record else verify)(args.root.resolve())
    except Exception as exc:
        print('BLOCKED:', str(exc) or type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

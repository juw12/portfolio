# Blender pass · authoring and automation

This project checks real Blender inspection results rather than trusting filenames or screenshots.

- Make or refine original 3D artwork in Blender. Preserve the editable native scene, original CAD, licences and approved references. Never use an exported triangle mesh as an engineering sign-off.
- Register each native scene under `scenes` in `.blender-pass/manifest.json`. List its `products` (including derived code, videos, sprites, GLBs or FBXs). Optional `animation` contains `start`, `end`, and `fps`. External or pre-existing source models belong in `imports`, with their role and any `cad` link. Do not use an import entry as a replacement for new native work. Add automation and 3D runtime inputs under `watch` and expand `script_scopes` for new app roots.
- Regenerate derivatives and inspect the actual host. For trusted assets only, run **`python -I -B tools/blender_gate.py --record`** from a fresh isolated Python environment with the official Blender Foundation `bpy` package (checked here with 5.3.1). Do not execute downloaded project scripts in an editor containing unsaved work. The check opens or imports each asset without saving over it. Commit the receipt with the changes.
- Run **`python -I -B tools/blender_gate.py`** on a full checkout before any 3D packaging, publishing or export automation. It needs Python 3.10+ and no Blender install. Stop on a nonzero exit. The verifier fails on missing or stale evidence, new recognized model files, unregistered common scene code within the source scopes, or a missing CAD reference. Never auto-regenerate the receipt on a release runner.
- For every new job, place the check after checkout and before any packaging or publishing. If a job generates new 3D art, it also needs a Blender pass on those exact files and a check **after generation**, before distribution. Review the evidence and host result. Do not include private materials in public repositories.

## Limits

The receipt binds inspected input bytes to reviewed outputs and runtime files. It is a change detector, not a signature or proof of artistic quality, watertightness, CAD tolerances, licensing, or a Unity playtest. It cannot infer every procedural scene or guess if arbitrary MP4, image or report content is 3D. Register these explicitly. Only checked-in integrations enforce this on jobs that call them. Unrelated 2D work does not need Blender.

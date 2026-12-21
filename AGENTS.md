## 3D and automated output

All new or changed 3D work must pass through Blender, including procedural scenes,
game props, renders, previews and video elements. Keep editable Blender sources and
upstream licences. Native engineering CAD and print data remain authoritative;
use Blender for visualization or export inspection, not as manufacturing approval.

Register the scene, its products and relevant generation code in `.blender-pass/manifest.json`.
Refresh evidence on a trusted workstation using the official background Blender Python
module. Verify with `python -I -B tools/blender_gate.py` **before** packaging or publishing.
Every new 3D automation must call that check and stop on a nonzero exit. Do not
recreate evidence in a release job or use a stale receipt. Verify the result in the target
app or player as well. See `.blender-pass/README.md` for scope and limitations.

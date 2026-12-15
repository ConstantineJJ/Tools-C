"""Run in factory background Blender with -- <new output directory>."""
import json
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from blender_capture import capture_viewport
from blender_saved import verify_saved_blend

assert bpy.app.background
folder = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
folder.mkdir()
obj = bpy.context.active_object
names = [obj.name]
scene = bpy.context.scene
source = folder / 'fixture.blend'
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(source))
assert verify_saved_blend(objects=names)['ok']
assert not verify_saved_blend(source, materials=['Absent'])['ok']
assert bpy.context.scene == scene and bpy.data.filepath == str(source) and not bpy.data.is_dirty
for invalid in ([], names * 2, obj.name, [None]):
    try:
        capture_viewport(folder/'invalid', target='asset', object_names=invalid)
    except ValueError:
        continue
    raise AssertionError('Invalid scope accepted')
for target in ('asset', 'prop', 'character'):
    image = capture_viewport(folder/target, target=target, object_names=names,
                             mode='material_preview', resolution=64)
    assert image['objects'] == names and image['target'] == target
(folder/'job.json').write_text(json.dumps(dict(source=str(source), objects=names, visual_compare=True)))
print('PASS 458 saved document and capture')

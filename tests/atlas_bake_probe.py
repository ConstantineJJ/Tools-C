"""Run in a disposable factory Blender session, never in the working scene."""
from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/blender-posteffects-polishing/scripts"))
from atlas_bake import AtlasBake

obj = bpy.data.objects["Cube"]
mat = bpy.data.materials.new("Example")
if mat.node_tree is None:
    mat.use_nodes = True
obj.data.materials.clear()
obj.data.materials.append(mat)
tree = mat.node_tree
out = tree.nodes.get("Material Output")
out.name = "Result"
source = tree.nodes.new("ShaderNodeRGB")
source.outputs[0].default_value = (1, 0, 0, 1)
surface = out.inputs["Surface"]
before = surface.links[0].from_socket
original = set(tree.nodes)
with tempfile.TemporaryDirectory() as work:
    job = AtlasBake(obj, [mat], obj.data.uv_layers.active.name, 32, work,
                    output="Result", sources={"COLOR": (source.name, 0)})
    job.prep("COLOR")
    assert surface.links[0].from_socket != before
    job.abort()
    assert surface.links[0].from_socket == before and set(tree.nodes) == original
    try:
        job.prep("ROUGH")
    except KeyError:
        pass
    else:
        raise AssertionError("Missing channel must not pass")
    assert surface.links[0].from_socket == before and set(tree.nodes) == original
    result = job.bake("COLOR", samples=1)
    assert Path(result["saved"]).is_file() and result["mean"][0] > 0.1, result
    assert surface.links[0].from_socket == before and set(tree.nodes) == original
    print("TOOLS_C_ATLAS_OK", bpy.app.version_string, result["mean"])

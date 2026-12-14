"""One reversible Blender atlas job. Use start/finish over MCP, bake in batch."""
from array import array
from pathlib import Path

import bpy


def mean_rgb(image):
    pixels = array("f", [0.0]) * len(image.pixels)
    image.pixels.foreach_get(pixels)
    count = len(pixels) // 4
    if not count:
        raise ValueError("Empty baked image")
    indices = range(0, count, max(1, count // 64))
    return [round(sum(pixels[4 * i + k] for i in indices) / len(indices), 3) for k in range(3)]


class AtlasBake:
    def __init__(self, root, materials, uv, size, folder, *, output="Material Output", sources=None):
        self.root, self.materials = root, list(dict.fromkeys(materials))
        self.uv, self.size, self.folder = uv, size, Path(folder)
        self.output, self.sources = output, sources or {}
        self.states = []
        self.image = self.scene_state = self.outcome = None

    def prep(self, kind):
        if self.states or bpy.app.is_job_running("OBJECT_BAKE"):
            raise RuntimeError("Another bake is active")
        if not self.materials or not self.uv or not 1 <= self.size <= 16384:
            raise ValueError("Specify source materials, UV layer and image size")
        if kind not in {"NORMAL", "AO", "COLOR", "ROUGH", "METAL"}:
            raise ValueError("Unknown atlas channel")
        self.kind = kind
        name = bpy.path.clean_name(self.root.name) + "_" + kind
        self.image = bpy.data.images.new(name, self.size, self.size, alpha=False)
        self.image.colorspace_settings.name = "sRGB" if kind == "COLOR" else "Non-Color"
        try:
            for material in self.materials:
                tree = material.node_tree
                surface = tree.nodes[self.output].inputs["Surface"]
                saved = [link.from_socket for link in surface.links]
                nodes = []
                self.states.append((tree, surface, saved, nodes, tree.nodes.active))
                target = tree.nodes.new("ShaderNodeTexImage")
                nodes.append(target)
                target.image = self.image
                if kind != "NORMAL":
                    if kind == "AO":
                        ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
                        nodes.append(ao)
                        source = ao.outputs["AO"]
                    else:
                        node, socket = self.sources[kind]
                        source = tree.nodes[node].outputs[socket]
                    emission = tree.nodes.new("ShaderNodeEmission")
                    nodes.append(emission)
                    tree.links.new(source, emission.inputs["Color"])
                    tree.links.new(emission.outputs[0], surface)
                tree.nodes.active = target
        except Exception:
            self.abort()
            raise

    def restore(self):
        while self.states:
            tree, surface, saved, nodes, active = self.states.pop()
            for node in reversed(nodes):
                tree.nodes.remove(node)
            if [link.from_socket for link in surface.links] != saved:
                for link in list(surface.links):
                    tree.links.remove(link)
                for source in saved:
                    tree.links.new(source, surface)
            tree.nodes.active = active
        if self.scene_state:
            sc, engine, samples, layer, selected, active = self.scene_state
            sc.cycles.samples = samples
            sc.render.engine = engine
            for obj in layer.objects:
                obj.select_set(obj in selected)
            layer.objects.active = active
            self.scene_state = None
        for handlers, callback in self._callbacks():
            if callback in handlers:
                handlers.remove(callback)

    def abort(self):
        """After cancelling in Blender, call once the job has stopped."""
        if bpy.app.is_job_running("OBJECT_BAKE"):
            raise RuntimeError("Cancel in Blender and wait for OBJECT_BAKE to stop")
        self.restore()
        if self.image is not None and not self.image.users:
            bpy.data.images.remove(self.image)
        self.image = None

    def _complete(self, *_):
        if self.outcome != "CANCELLED":
            self.outcome = "FINISHED"

    def _cancel(self, *_):
        self.outcome = "CANCELLED"

    def _callbacks(self):
        return [(bpy.app.handlers.object_bake_complete, self._complete),
                (bpy.app.handlers.object_bake_cancel, self._cancel)]

    def _run(self, kind, samples, asynchronous):
        objects = [obj for obj in (self.root, *self.root.children_recursive)
                   if obj.type == "MESH" and any(slot.material in self.materials for slot in obj.material_slots)]
        if not objects or any(self.uv not in obj.data.uv_layers or
                              any(slot.material not in self.materials for slot in obj.material_slots)
                              for obj in objects):
            raise ValueError("Check atlas UV and material coverage on all selected meshes")
        self.prep(kind)
        self.outcome = None
        try:
            sc, layer = bpy.context.scene, bpy.context.view_layer
            self.scene_state = (sc, sc.render.engine, sc.cycles.samples, layer,
                                set(bpy.context.selected_objects), layer.objects.active)
            sc.render.engine = "CYCLES"
            sc.cycles.samples = samples
            for obj in layer.objects:
                obj.select_set(obj in objects)
            layer.objects.active = objects[0]
            options = dict(type="NORMAL" if kind == "NORMAL" else "EMIT", margin=8,
                           margin_type="EXTEND", use_clear=True, uv_layer=self.uv)
            if asynchronous:
                for handlers, callback in self._callbacks():
                    handlers.append(callback)
                window = bpy.context.window_manager.windows[0]
                area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
                region = next(r for r in area.regions if r.type == "WINDOW")
                with bpy.context.temp_override(window=window, area=area, region=region):
                    status = bpy.ops.object.bake("INVOKE_DEFAULT", **options)
            else:
                status = bpy.ops.object.bake(**options)
            if "CANCELLED" in status:
                raise RuntimeError("Bake cancelled")
            if "FINISHED" in status:
                self._complete()
            return status
        except Exception:
            self.abort()
            raise

    def bake(self, kind, samples=64):
        self._run(kind, samples, False)
        return self.finish()

    def start(self, kind, samples=64):
        return self._run(kind, samples, True)

    def finish(self):
        if bpy.app.is_job_running("OBJECT_BAKE"):
            return "RUNNING"
        if self.outcome != "FINISHED" or not self.states:
            self.abort()
            raise RuntimeError("No completed bake to save")
        self.restore()
        image, self.image = self.image, None
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / (image.name + ".png")
        if path.exists():
            raise FileExistsError(path)
        image.filepath_raw = str(path)
        image.file_format = "PNG"
        image.save()
        return dict(saved=str(path), mean=mean_rgb(image))

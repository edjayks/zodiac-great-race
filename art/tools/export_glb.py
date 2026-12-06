"""Exports every top-level mesh object in the open .blend to assets/props/models/.

Each object becomes its own .glb named after the object in snake_case, for
example the object "TreeBlossomA" becomes tree_blossom_a.glb. Objects are
exported at the world origin (their X/Y offset in the .blend is ignored), so
lay variants out side by side in Blender freely.

Usage (one file):
    blender --background art/props/tree_blossom.blend --python art/tools/export_glb.py
All files at once: art/tools/export_all.sh
"""
import os
import re

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_OUT = os.path.join(ROOT, "assets", "props", "models")


def snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower().replace(" ", "_")


def export_objects(objs, out_dir=DEFAULT_OUT):
    os.makedirs(out_dir, exist_ok=True)
    for o in objs:
        saved = o.location.copy()
        o.location = (0.0, 0.0, 0.0)
        for other in bpy.context.scene.objects:
            other.select_set(other == o)
        bpy.context.view_layer.objects.active = o
        path = os.path.join(out_dir, snake(o.name) + ".glb")
        bpy.ops.export_scene.gltf(
            filepath=path,
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_yup=True,
            export_normals=True,
            export_materials="EXPORT",
            export_extras=False,
            export_cameras=False,
            export_lights=False,
        )
        o.location = saved
        print("exported", path)


if __name__ == "__main__":
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent is None]
    export_objects(objs)

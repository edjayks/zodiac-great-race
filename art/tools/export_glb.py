"""Exports every top-level object in the open .blend to a .glb that Godot uses.

Each top-level object (a mesh, or an empty with child meshes such as a kart and its wheels)
becomes its own .glb named after the object in snake_case: "TreeBlossomA" becomes
tree_blossom_a.glb and "KartDragon" becomes kart_dragon.glb. Children are exported with their
parent. Objects are exported at the world origin (their X/Y offset in the .blend is ignored),
so lay variants out side by side in Blender freely.

Where files go: a .blend in art/<folder>/ exports to assets/<folder>/models/, for example
art/props/ -> assets/props/models/ and art/karts/ -> assets/karts/models/.

Usage (one file):
    blender --background art/props/tree_blossom.blend --python art/tools/export_glb.py
All files at once: art/tools/export_all.sh
"""
import os
import re

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower().replace(" ", "_")


def out_dir_for(blend_path):
    folder = os.path.basename(os.path.dirname(os.path.abspath(blend_path)))
    return os.path.join(ROOT, "assets", folder, "models")


def export_objects(objs, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for o in objs:
        saved = o.location.copy()
        o.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
        keep = {o} | set(o.children_recursive)
        for other in bpy.context.scene.objects:
            other.select_set(other in keep)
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
            export_vertex_color="ACTIVE",
            export_extras=False,
            export_cameras=False,
            export_lights=False,
        )
        o.location = saved
        print("exported", path)


if __name__ == "__main__":
    tops = [o for o in bpy.context.scene.objects if o.parent is None and o.type in ("MESH", "EMPTY")]
    export_objects(tops, out_dir_for(bpy.data.filepath))

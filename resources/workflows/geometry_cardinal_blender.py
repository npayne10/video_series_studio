"""Blender background worker for physically perpendicular cardinal cameras.

Executed only by VerifiedGeometryCameraProvider after authority checks.
Coordinates: +X right, +Y rear, +Z up. Front looks from -Y.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def main() -> None:
    arguments = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    mesh_path = arguments["geometry_path"]
    if mesh_path.lower().endswith(".glb"):
        bpy.ops.import_scene.gltf(filepath=mesh_path)
    else:
        raise RuntimeError("Unsupported verified geometry extension")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("Verified geometry contains no renderable mesh")
    corners = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    minimum = Vector(tuple(min(point[axis] for point in corners) for axis in range(3)))
    maximum = Vector(tuple(max(point[axis] for point in corners) for axis in range(3)))
    bounds = maximum - minimum
    if min(bounds) <= 0.00001:
        raise RuntimeError("Geometry must have nonzero X, Y and Z extent")
    center = (minimum + maximum) * 0.5
    view = arguments["view"]
    directions = {
        "front": Vector((0, -1, 0)),
        "rear": Vector((0, 1, 0)),
        "left": Vector((-1, 0, 0)),
        "right": Vector((1, 0, 0)),
    }
    direction = directions[view]
    camera_data = bpy.data.cameras.new("Governed Orthographic Camera")
    camera = bpy.data.objects.new("Governed Orthographic Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = center + direction * (max(bounds) * 3.0)
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    width = int(arguments["width"])
    height = int(arguments["height"])
    projected_width = bounds.x if view in {"front", "rear"} else bounds.y
    camera_data.ortho_scale = max(projected_width * 1.2, bounds.z * 1.2 * width / height)
    bpy.context.scene.camera = camera

    world = bpy.data.worlds.new("Neutral Studio")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
    background.inputs["Strength"].default_value = 0.8
    bpy.context.scene.world = world
    light_data = bpy.data.lights.new("Studio Area", "AREA")
    light = bpy.data.objects.new("Studio Area", light_data)
    bpy.context.collection.objects.link(light)
    light.location = center + Vector((max(bounds) * 2, -max(bounds) * 2, max(bounds) * 3))
    light_data.energy = 1000
    light_data.shape = "DISK"
    light_data.size = max(bounds) * 3
    bpy.context.scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = arguments["output_path"]
    scene.camera.data.lens = 50
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = False
    bpy.ops.render.render(write_still=True)
    # Auditable pose is derived from geometry and fixed cardinal world axes.
    Path(arguments["pose_path"]).write_text(
        json.dumps(
            {
                "projection": "ORTHO",
                "view": view,
                "position": list(camera.location),
                "rotation_euler_radians": list(camera.rotation_euler),
                "orthographic_scale": camera_data.ortho_scale,
                "bounds_xyz": list(bounds),
                "center_xyz": list(center),
                "resolution": [width, height],
                "camera_matrix_world": [list(row) for row in camera.matrix_world],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()

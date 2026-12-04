from pathlib import Path
import math

import bmesh
import bpy
from mathutils import Euler, Vector

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def _reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _create_segmented_limb_mesh(name: str, height: float = 2.0, rings: int = 4):
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.5)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=rings, use_grid_fill=True)
    for v in bm.verts:
        # Shift Z into [0, height] so Root is at (0, 0, 0)
        v.co.z = (v.co.z + 0.25) / 0.5 * height
    bm.to_mesh(mesh)
    bm.free()
    return obj


def _create_armature(
    name: str,
    bone_specs: list[tuple[str, tuple[float, float, float], tuple[float, float, float], str | None]],
):
    arm_data = bpy.data.armatures.new(f"{name}_Data")
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = arm_data.edit_bones
    created = {}
    for bname, head, tail, parent_name in bone_specs:
        eb = edit_bones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        if parent_name is not None:
            eb.parent = created[parent_name]
        created[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def _bind_mesh(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True
    mod.use_bone_envelopes = False


def _assign_standard_two_bone_weights(
    mesh_obj: bpy.types.Object,
    lower_bone: str = "Lower",
    upper_bone: str = "Upper",
    split_z: float = 1.0,
) -> None:
    vg_lower = mesh_obj.vertex_groups.new(name=lower_bone)
    vg_upper = mesh_obj.vertex_groups.new(name=upper_bone)
    for v in mesh_obj.data.vertices:
        z = v.co.z
        if z < split_z - 0.25:
            vg_lower.add([v.index], 1.0, "REPLACE")
        elif z > split_z + 0.25:
            vg_upper.add([v.index], 1.0, "REPLACE")
        else:
            t = (z - (split_z - 0.25)) / 0.5
            vg_lower.add([v.index], max(0.0, 1.0 - t), "REPLACE")
            vg_upper.add([v.index], min(1.0, t), "REPLACE")


def _save_fixture(filename: str) -> None:
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    target = EXAMPLES_DIR / filename
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
    print(f"Saved fixture: {target}")


def build_01_valid_rig() -> None:
    _reset_scene()
    arm = _create_armature(
        "ValidRig",
        [
            ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None),
            ("Lower", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "Root"),
            ("Upper", (0.0, 0.0, 1.0), (0.0, 0.0, 2.0), "Lower"),
        ],
    )
    mesh = _create_segmented_limb_mesh("ValidBody")
    _bind_mesh(mesh, arm)
    _assign_standard_two_bone_weights(mesh)
    _save_fixture("01_valid_rig.blend")


def build_02_too_many_influences() -> None:
    _reset_scene()
    arm = _create_armature(
        "TooManyInfluencesRig",
        [
            ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None),
            ("Bone1", (0.0, 0.0, 0.0), (0.0, 0.0, 0.5), "Root"),
            ("Bone2", (0.0, 0.0, 0.5), (0.0, 0.0, 1.0), "Bone1"),
            ("Bone3", (0.0, 0.0, 1.0), (0.0, 0.0, 1.5), "Bone2"),
            ("Bone4", (0.0, 0.0, 1.5), (0.0, 0.0, 1.8), "Bone3"),
            ("Bone5", (0.0, 0.0, 1.8), (0.0, 0.0, 2.0), "Bone4"),
        ],
    )
    mesh = _create_segmented_limb_mesh("OverWeightedBody")
    _bind_mesh(mesh, arm)
    vgs = [mesh.vertex_groups.new(name=f"Bone{i}") for i in range(1, 6)]
    for idx, v in enumerate(mesh.data.vertices):
        if idx < 4:
            # 5 influences of 0.2 each
            for vg in vgs:
                vg.add([v.index], 0.2, "REPLACE")
        else:
            vgs[0].add([v.index], 1.0, "REPLACE")
    _save_fixture("02_too_many_influences.blend")


def build_03_unweighted_vertices() -> None:
    _reset_scene()
    arm = _create_armature(
        "UnweightedRig",
        [
            ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None),
            ("Lower", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "Root"),
            ("Upper", (0.0, 0.0, 1.0), (0.0, 0.0, 2.0), "Lower"),
        ],
    )
    mesh = _create_segmented_limb_mesh("UnweightedBody")
    _bind_mesh(mesh, arm)
    vg_lower = mesh.vertex_groups.new(name="Lower")
    vg_upper = mesh.vertex_groups.new(name="Upper")
    for idx, v in enumerate(mesh.data.vertices):
        if idx < 4:
            # Leave first 4 vertices completely unweighted
            continue
        if v.co.z <= 1.0:
            vg_lower.add([v.index], 1.0, "REPLACE")
        else:
            vg_upper.add([v.index], 1.0, "REPLACE")
    _save_fixture("03_unweighted_vertices.blend")


def build_04_bad_transforms() -> None:
    _reset_scene()
    arm = _create_armature(
        "BadTransformsRig",
        [
            ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None),
            ("Lower", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "Root"),
            ("Upper", (0.0, 0.0, 1.0), (0.0, 0.0, 2.0), "Lower"),
        ],
    )
    mesh = _create_segmented_limb_mesh("BadTransformsBody")
    _bind_mesh(mesh, arm)
    _assign_standard_two_bone_weights(mesh)

    # Introduce unapplied scale and rotation
    arm.scale = (1.5, 1.0, 1.0)
    arm.rotation_euler = Euler((math.radians(15.0), 0.0, 0.0), "XYZ")
    mesh.scale = (1.0, 1.25, 1.0)
    _save_fixture("04_bad_transforms.blend")


def build_05_root_weighted() -> None:
    _reset_scene()
    arm = _create_armature(
        "RootWeightedRig",
        [
            ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None),
            ("Lower", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "Root"),
            ("Upper", (0.0, 0.0, 1.0), (0.0, 0.0, 2.0), "Lower"),
        ],
    )
    mesh = _create_segmented_limb_mesh("RootWeightedBody")
    _bind_mesh(mesh, arm)
    vg_root = mesh.vertex_groups.new(name="Root")
    vg_lower = mesh.vertex_groups.new(name="Lower")
    vg_upper = mesh.vertex_groups.new(name="Upper")
    for idx, v in enumerate(mesh.data.vertices):
        if idx < 4:
            vg_root.add([v.index], 1.0, "REPLACE")
        elif v.co.z <= 1.0:
            vg_lower.add([v.index], 1.0, "REPLACE")
        else:
            vg_upper.add([v.index], 1.0, "REPLACE")
    _save_fixture("05_root_weighted.blend")


def main() -> None:
    build_01_valid_rig()
    build_02_too_many_influences()
    build_03_unweighted_vertices()
    build_04_bad_transforms()
    build_05_root_weighted()
    print("All 5 RbxRigCheck example fixtures generated successfully.")


if __name__ == "__main__":
    main()
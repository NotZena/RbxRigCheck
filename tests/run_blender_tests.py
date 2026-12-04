from pathlib import Path
import sys

import bpy
from mathutils import Euler

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = REPO_ROOT / "examples"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import rbx_rig_check  # noqa: E402
from rbx_rig_check.results import Severity  # noqa: E402
from rbx_rig_check.scanner import scan_rig  # noqa: E402


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _snapshot_scene() -> dict:
    view_layer = bpy.context.view_layer
    active = view_layer.objects.active
    snap = {
        "_counts": (
            len(bpy.data.objects),
            len(bpy.data.meshes),
            len(bpy.data.armatures),
        ),
        "_active": active.name if active is not None else None,
        "_mode": bpy.context.mode,
        "objects": {},
    }

    for obj in bpy.data.objects:
        try:
            selected = obj.select_get(view_layer=view_layer)
        except RuntimeError:
            selected = None

        entry = {
            "location": tuple(round(x, 6) for x in obj.location),
            "rotation_mode": obj.rotation_mode,
            "rotation_euler": tuple(round(x, 6) for x in obj.rotation_euler),
            "rotation_quaternion": tuple(round(x, 6) for x in obj.rotation_quaternion),
            "rotation_axis_angle": tuple(round(x, 6) for x in obj.rotation_axis_angle),
            "scale": tuple(round(x, 6) for x in obj.scale),
            "parent": obj.parent.name if obj.parent is not None else None,
            "parent_type": obj.parent_type,
            "parent_bone": obj.parent_bone,
            "matrix_parent_inverse": tuple(
                round(x, 6) for row in obj.matrix_parent_inverse for x in row
            ),
            "selected": selected,
            "vertex_groups": [(vg.name, vg.index) for vg in obj.vertex_groups],
            "modifiers": [
                (
                    m.name,
                    m.type,
                    m.show_viewport,
                    m.object.name if m.type == "ARMATURE" and m.object else None,
                    m.use_vertex_groups if m.type == "ARMATURE" else None,
                    m.use_bone_envelopes if m.type == "ARMATURE" else None,
                )
                for m in obj.modifiers
            ],
        }
        if obj.type == "MESH":
            entry["verts"] = [
                (
                    tuple(round(c, 6) for c in v.co),
                    tuple((g.group, round(g.weight, 6)) for g in v.groups),
                )
                for v in obj.data.vertices
            ]
        elif obj.type == "ARMATURE":
            entry["pose_position"] = obj.data.pose_position
            entry["bones"] = [
                (
                    b.name,
                    b.parent.name if b.parent else None,
                    tuple(round(c, 6) for c in b.head_local),
                    tuple(round(c, 6) for c in b.tail_local),
                    b.use_deform,
                )
                for b in obj.data.bones
            ]
            entry["pose_bones"] = [
                (
                    pb.name,
                    tuple(round(c, 6) for c in pb.location),
                    pb.rotation_mode,
                    tuple(round(c, 6) for c in pb.rotation_quaternion),
                    tuple(round(c, 6) for c in pb.rotation_euler),
                    tuple(round(c, 6) for c in pb.scale),
                )
                for pb in obj.pose.bones
            ]
        snap["objects"][obj.name] = entry
    return snap


def _find_armature() -> bpy.types.Object:
    for obj in bpy.context.scene.objects:
        if obj.type == "ARMATURE":
            return obj
    raise RuntimeError("No Armature found in fixture.")


def _run_fixture(
    filename: str,
    expected_errors: set[str],
    expected_warnings: set[str] | None = None,
):
    filepath = EXAMPLES_DIR / filename
    _assert(
        filepath.exists(),
        f"Missing fixture '{filepath}'. Run tests/build_fixtures.py first.",
    )

    bpy.ops.wm.open_mainfile(filepath=str(filepath))
    arm = _find_armature()
    before = _snapshot_scene()
    dirty_before = bpy.data.is_dirty

    report = scan_rig(bpy.context.scene, arm, view_layer=bpy.context.view_layer)
    _assert(
        bpy.data.is_dirty == dirty_before,
        f"Pure scan_rig() dirtied blend data on {filename}!",
    )
    _assert(
        before == _snapshot_scene(),
        f"scan_rig() mutated scene state on {filename}!",
    )

    props = bpy.context.scene.rbx_rig_check
    props.target_armature = arm
    op_result = bpy.ops.rbx_rig_check.scan()
    _assert(op_result == {"FINISHED"}, f"Operator failed on {filename}: {op_result}")
    _assert(
        before == _snapshot_scene(),
        f"rbx_rig_check.scan operator mutated scene state on {filename}!",
    )

    actual_errors = {
        f.check_id for f in report.findings if f.severity == Severity.ERROR
    }
    _assert(
        actual_errors == expected_errors,
        f"{filename}: expected errors {expected_errors}, got {actual_errors}",
    )

    actual_warnings = {
        f.check_id for f in report.findings if f.severity == Severity.WARNING
    }
    if expected_warnings is not None:
        _assert(
            actual_warnings == expected_warnings,
            f"{filename}: expected warnings {expected_warnings}, got {actual_warnings}",
        )

    print(
        f"[PASS] {filename}: errors={report.error_count}, "
        f"warnings={report.warning_count}, passed={report.pass_count}"
    )
    return report


def _test_edge_cases() -> None:
    # 1. Unrelated scene prop ignored & non-bone helper vertex group ignored
    bpy.ops.wm.open_mainfile(filepath=str(EXAMPLES_DIR / "01_valid_rig.blend"))
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(5.0, 0.0, 0.0))
    arm = _find_armature()
    mesh_obj = bpy.data.objects["ValidBody"]
    cloth_vg = mesh_obj.vertex_groups.new(name="ClothPin")
    cloth_vg.add([0, 1], 1.0, "REPLACE")
    report = scan_rig(bpy.context.scene, arm, include_selected_meshes=False)
    err_ids = {f.check_id for f in report.findings if f.severity == Severity.ERROR}
    warn_ids = {f.check_id for f in report.findings if f.severity == Severity.WARNING}
    _assert(not err_ids, f"Unexpected errors with non-bone vertex group: {err_ids}")
    _assert(
        warn_ids == {"CHK_REL_ORPHAN_VGROUPS"},
        f"Expected only CHK_REL_ORPHAN_VGROUPS warning, got {warn_ids}",
    )
    print("[PASS] Edge case: unrelated prop & non-bone vertex group")

    # 2. Unparented non-deform IK/control bone ignored as skeleton root
    bpy.ops.wm.open_mainfile(filepath=str(EXAMPLES_DIR / "01_valid_rig.blend"))
    arm = _find_armature()
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ik = arm.data.edit_bones.new("IK_Control")
    ik.head = (1.0, 0.0, 1.0)
    ik.tail = (1.0, 0.0, 1.3)
    ik.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    report_ik = scan_rig(bpy.context.scene, arm)
    _assert(
        report_ik.error_count == 0 and report_ik.warning_count == 0,
        f"Unparented non-deform IK bone caused false positives: {report_ik.findings}",
    )
    print("[PASS] Edge case: non-deform control bone ignored by root check")

    # 3. Multi-root custom deform rig produces warning only, zero false errors
    bpy.ops.wm.open_mainfile(filepath=str(EXAMPLES_DIR / "01_valid_rig.blend"))
    arm = _find_armature()
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in list(arm.data.edit_bones):
        if b.name == "Root":
            arm.data.edit_bones.remove(b)
    extra = arm.data.edit_bones.new("WingRoot")
    extra.head = (0.5, 0.0, 1.0)
    extra.tail = (1.0, 0.0, 1.0)
    extra.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    report_multi = scan_rig(bpy.context.scene, arm)
    multi_errs = {f.check_id for f in report_multi.findings if f.severity == Severity.ERROR}
    multi_warns = {f.check_id for f in report_multi.findings if f.severity == Severity.WARNING}
    _assert(not multi_errs, f"Multi-root custom rig caused false errors: {multi_errs}")
    _assert(
        "CHK_ROOT_SINGLE" in multi_warns,
        f"Expected CHK_ROOT_SINGLE warning on multi-root rig, got {multi_warns}",
    )
    print("[PASS] Edge case: multi-root custom rig produces no false errors")

    # 4. Excluded ViewLayer collection with include_selected_meshes=True does not crash
    excluded_col = bpy.data.collections.new("ExcludedCol")
    bpy.context.scene.collection.children.link(excluded_col)
    bpy.ops.mesh.primitive_cube_add()
    hidden_cube = bpy.context.active_object
    for c in list(hidden_cube.users_collection):
        c.objects.unlink(hidden_cube)
    excluded_col.objects.link(hidden_cube)
    bpy.context.view_layer.layer_collection.children["ExcludedCol"].exclude = True
    scan_rig(
        bpy.context.scene,
        arm,
        include_selected_meshes=True,
        view_layer=bpy.context.view_layer,
    )
    print("[PASS] Edge case: excluded ViewLayer collection handled safely")

    # 5. Child mesh targeting a DIFFERENT armature does not cascade into weight errors
    bpy.ops.wm.open_mainfile(filepath=str(EXAMPLES_DIR / "01_valid_rig.blend"))
    arm = _find_armature()
    other_arm_data = bpy.data.armatures.new("OtherRigData")
    other_arm = bpy.data.objects.new("OtherRig", other_arm_data)
    bpy.context.scene.collection.objects.link(other_arm)
    body = bpy.data.objects["ValidBody"]
    body.modifiers["Armature"].object = other_arm
    report_wrong = scan_rig(bpy.context.scene, arm)
    wrong_errs = {f.check_id for f in report_wrong.findings if f.severity == Severity.ERROR}
    _assert(
        wrong_errs == {"CHK_MOD_WRONG_TARGET"},
        f"Expected only CHK_MOD_WRONG_TARGET, got {wrong_errs}",
    )
    print("[PASS] Edge case: wrong-armature modifier does not cascade weight errors")

    # 6. Pose Mode residual rotation & off-origin root produce WARNINGs (not ERRORs)
    bpy.ops.wm.open_mainfile(filepath=str(EXAMPLES_DIR / "01_valid_rig.blend"))
    arm = _find_armature()
    arm.pose.bones["Upper"].rotation_mode = "XYZ"
    arm.pose.bones["Upper"].rotation_euler = Euler((0.4, 0.0, 0.0), "XYZ")
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm.data.edit_bones["Root"].head = (0.0, 0.0, 0.5)
    bpy.ops.object.mode_set(mode="OBJECT")
    report_pose_root = scan_rig(bpy.context.scene, arm)
    pr_warns = {f.check_id for f in report_pose_root.findings if f.severity == Severity.WARNING}
    _assert(
        report_pose_root.error_count == 0
        and {"CHK_TRANSFORMS_POSE", "CHK_ROOT_POSITION"} <= pr_warns,
        f"Expected pose + root warnings with 0 errors, got {report_pose_root.findings}",
    )
    print("[PASS] Edge case: Pose Mode and off-origin root emit warnings")

    # 7. Select Object operator selects the exact object cleanly
    res = bpy.ops.rbx_rig_check.select_object(object_name="ValidBody")
    _assert(res == {"FINISHED"}, f"select_object failed: {res}")
    _assert(
        bpy.context.view_layer.objects.active == bpy.data.objects["ValidBody"]
        and bpy.data.objects["ValidBody"].select_get(),
        "select_object did not select ValidBody as active object",
    )
    print("[PASS] Edge case: select_object selects exact target")


def _test_register_lifecycle() -> None:
    rbx_rig_check.unregister()
    _assert(
        not hasattr(bpy.types.Scene, "rbx_rig_check"),
        "Scene.rbx_rig_check was not deleted on unregister()",
    )
    rbx_rig_check.register()
    _assert(
        hasattr(bpy.types.Scene, "rbx_rig_check"),
        "Scene.rbx_rig_check was not restored on re-register()",
    )
    print("[PASS] Register/unregister lifecycle")


def main() -> None:
    print(f"Running RbxRigCheck tests on Blender {bpy.app.version_string}")
    _assert(
        bpy.app.version[:2] == (5, 2),
        f"Expected Blender 5.2 LTS, running {bpy.app.version_string}",
    )

    rbx_rig_check.register()

    _run_fixture("01_valid_rig.blend", expected_errors=set(), expected_warnings=set())

    r2 = _run_fixture(
        "02_too_many_influences.blend",
        expected_errors={"CHK_MAX_INFLUENCES"},
        expected_warnings=set(),
    )
    err2 = next(f for f in r2.findings if f.check_id == "CHK_MAX_INFLUENCES")
    _assert(err2.vertex_indices == (0, 1, 2, 3), f"Unexpected >4 indices: {err2.vertex_indices}")

    r3 = _run_fixture(
        "03_unweighted_vertices.blend",
        expected_errors=set(),
        expected_warnings={"CHK_UNWEIGHTED_VERTS"},
    )
    warn3 = next(f for f in r3.findings if f.check_id == "CHK_UNWEIGHTED_VERTS")
    _assert(warn3.vertex_indices == (0, 1, 2, 3), f"Unexpected unweighted indices: {warn3.vertex_indices}")

    _run_fixture(
        "04_bad_transforms.blend",
        expected_errors={"CHK_TRANSFORMS_ARMATURE", "CHK_TRANSFORMS_MESH"},
        expected_warnings=set(),
    )

    r5 = _run_fixture(
        "05_root_weighted.blend",
        expected_errors={"CHK_ROOT_WEIGHTS"},
        expected_warnings=set(),
    )
    err5 = next(f for f in r5.findings if f.check_id == "CHK_ROOT_WEIGHTS")
    _assert(err5.vertex_indices == (0, 1, 2, 3), f"Unexpected root-weighted indices: {err5.vertex_indices}")

    _test_edge_cases()
    _test_register_lifecycle()
    print("All RbxRigCheck v0.1.1 tests passed.")


if __name__ == "__main__":
    main()
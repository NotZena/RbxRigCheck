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
    snap = {}
    for obj in bpy.data.objects:
        entry = {
            "location": tuple(obj.location),
            "scale": tuple(obj.scale),
            "modifiers": [(m.name, m.type) for m in obj.modifiers],
        }
        if obj.type == "MESH":
            entry["verts"] = [
                (
                    tuple(v.co),
                    tuple((g.group, round(g.weight, 6)) for g in v.groups),
                )
                for v in obj.data.vertices
            ]
        snap[obj.name] = entry
    return snap


def _find_armature() -> bpy.types.Object:
    for obj in bpy.context.scene.objects:
        if obj.type == "ARMATURE":
            return obj
    raise RuntimeError("No Armature found in fixture.")


def _run_fixture(filename: str, expected_errors: set[str], expect_zero_warnings: bool = False):
    filepath = EXAMPLES_DIR / filename
    _assert(filepath.exists(), f"Missing fixture '{filepath}'. Run tests/build_fixtures.py first.")

    bpy.ops.wm.open_mainfile(filepath=str(filepath))
    arm = _find_armature()
    before = _snapshot_scene()

    # Exercise both pure scanner and registered Blender operator
    report = scan_rig(bpy.context.scene, arm)
    props = bpy.context.scene.rbx_rig_check
    props.target_armature = arm
    op_result = bpy.ops.rbx_rig_check.scan()
    _assert(op_result == {"FINISHED"}, f"Operator failed on {filename}: {op_result}")

    after = _snapshot_scene()
    _assert(before == after, f"Scanner modified scene data on {filename}!")

    actual_errors = {
        f.check_id for f in report.findings if f.severity == Severity.ERROR
    }
    _assert(
        actual_errors == expected_errors,
        f"{filename}: expected errors {expected_errors}, got {actual_errors}",
    )

    if expect_zero_warnings:
        _assert(
            report.warning_count == 0,
            f"{filename}: expected 0 warnings, got {report.warning_count}",
        )

    print(
        f"[PASS] {filename}: errors={report.error_count}, "
        f"warnings={report.warning_count}, passed={report.pass_count}"
    )
    return report


def _test_edge_cases() -> None:
    # Edge Case A: Unrelated scene prop mesh must NOT trigger false errors
    bpy.ops.wm.open_mainfile(filepath=str(EXAMPLES_DIR / "01_valid_rig.blend"))
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(5.0, 0.0, 0.0))
    arm = _find_armature()
    report = scan_rig(bpy.context.scene, arm, include_selected_meshes=False)
    _assert(
        report.error_count == 0 and report.warning_count == 0,
        f"Unrelated prop caused false positives: {report.findings}",
    )
    print("[PASS] Edge case: unrelated scene prop ignored")

    # Edge Case B: Pose Mode residual rotation triggers WARNING, not ERROR
    arm.pose.bones["Upper"].rotation_mode = "XYZ"
    arm.pose.bones["Upper"].rotation_euler = Euler((0.4, 0.0, 0.0), "XYZ")
    report_pose = scan_rig(bpy.context.scene, arm)
    warn_ids = {f.check_id for f in report_pose.findings if f.severity == Severity.WARNING}
    _assert(
        "CHK_TRANSFORMS_POSE" in warn_ids and report_pose.error_count == 0,
        f"Expected CHK_TRANSFORMS_POSE warning, got {report_pose.findings}",
    )
    print("[PASS] Edge case: Pose Mode rotation warning")

    # Edge Case C: Off-origin root bone triggers CHK_ROOT_POSITION error
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm.data.edit_bones["Root"].head = (0.0, 0.0, 0.5)
    bpy.ops.object.mode_set(mode="OBJECT")
    report_root = scan_rig(bpy.context.scene, arm)
    err_ids = {f.check_id for f in report_root.findings if f.severity == Severity.ERROR}
    _assert(
        "CHK_ROOT_POSITION" in err_ids,
        f"Expected CHK_ROOT_POSITION error, got {report_root.findings}",
    )
    print("[PASS] Edge case: off-origin root bone error")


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

    _run_fixture("01_valid_rig.blend", expected_errors=set(), expect_zero_warnings=True)
    r2 = _run_fixture("02_too_many_influences.blend", expected_errors={"CHK_MAX_INFLUENCES"})
    err2 = next(f for f in r2.findings if f.check_id == "CHK_MAX_INFLUENCES")
    _assert(err2.vertex_indices == (0, 1, 2, 3), f"Unexpected >4 vertex indices: {err2.vertex_indices}")

    r3 = _run_fixture("03_unweighted_vertices.blend", expected_errors={"CHK_UNWEIGHTED_VERTS"})
    err3 = next(f for f in r3.findings if f.check_id == "CHK_UNWEIGHTED_VERTS")
    _assert(err3.vertex_indices == (0, 1, 2, 3), f"Unexpected unweighted indices: {err3.vertex_indices}")

    _run_fixture(
        "04_bad_transforms.blend",
        expected_errors={"CHK_TRANSFORMS_ARMATURE", "CHK_TRANSFORMS_MESH"},
    )

    r5 = _run_fixture("05_root_weighted.blend", expected_errors={"CHK_ROOT_WEIGHTS"})
    err5 = next(f for f in r5.findings if f.check_id == "CHK_ROOT_WEIGHTS")
    _assert(err5.vertex_indices == (0, 1, 2, 3), f"Unexpected root-weighted indices: {err5.vertex_indices}")

    _test_edge_cases()
    _test_register_lifecycle()
    print("All RbxRigCheck tests passed.")


if __name__ == "__main__":
    main()
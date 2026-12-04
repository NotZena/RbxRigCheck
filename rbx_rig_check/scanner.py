import bpy

from .checks import check_relationships, check_root, check_transforms, check_weights
from .checks.relationships import MeshRelation
from .results import Finding, ScanReport, Severity


def discover_related_meshes(
    scene: bpy.types.Scene,
    arm_obj: bpy.types.Object,
    include_selected_meshes: bool = False,
) -> list[MeshRelation]:
    arm_bone_names = {bone.name for bone in arm_obj.data.bones}
    relations: list[MeshRelation] = []

    for obj in scene.objects:
        if obj.type != "MESH":
            continue

        is_child = obj.parent == arm_obj
        has_target_mod = any(
            m.type == "ARMATURE" and m.object == arm_obj for m in obj.modifiers
        )
        is_selected = include_selected_meshes and obj.select_get()

        if not (is_child or has_target_mod or is_selected):
            continue

        matching_groups = sum(
            1 for vg in obj.vertex_groups if vg.name in arm_bone_names
        )
        relations.append(
            MeshRelation(
                mesh_obj=obj,
                is_child=is_child,
                has_target_armature_mod=has_target_mod,
                is_selected=is_selected,
                matching_bone_group_count=matching_groups,
            )
        )

    relations.sort(key=lambda r: r.mesh_obj.name)
    return relations


def scan_rig(
    scene: bpy.types.Scene,
    arm_obj: bpy.types.Object,
    include_selected_meshes: bool = False,
) -> ScanReport:
    if arm_obj is None or arm_obj.type != "ARMATURE":
        raise ValueError("scan_rig requires a valid Armature object.")

    report = ScanReport(armature_name=arm_obj.name)
    relations = discover_related_meshes(
        scene=scene,
        arm_obj=arm_obj,
        include_selected_meshes=include_selected_meshes,
    )

    rel_findings, skinned_meshes = check_relationships(arm_obj, relations)
    report.findings.extend(rel_findings)

    related_mesh_objects = [rel.mesh_obj for rel in relations]
    report.findings.extend(check_transforms(arm_obj, related_mesh_objects))
    report.findings.extend(check_root(arm_obj, skinned_meshes))
    report.findings.extend(check_weights(arm_obj, skinned_meshes))

    # Keep deterministic ordering: ERROR -> WARNING -> PASS
    severity_rank = {
        Severity.ERROR: 0,
        Severity.WARNING: 1,
        Severity.PASS: 2,
    }
    report.findings.sort(key=lambda f: severity_rank[f.severity])
    return report
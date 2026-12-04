import math

import bpy

from ..results import Finding, Severity

_WEIGHT_THRESHOLD = 1e-5
_NORM_TOLERANCE = 0.01
_MAX_INFLUENCES = 4


def check_weights(
    arm_obj: bpy.types.Object,
    skinned_meshes: list[bpy.types.Object],
) -> list[Finding]:
    findings: list[Finding] = []

    if not skinned_meshes:
        return findings

    arm_bone_names = {bone.name for bone in arm_obj.data.bones}
    non_deform_names = {
        bone.name for bone in arm_obj.data.bones if not bone.use_deform
    }

    for mesh_obj in skinned_meshes:
        mesh_data = mesh_obj.data
        if len(mesh_data.vertices) == 0:
            findings.append(
                Finding(
                    check_id="CHK_WEIGHTS_EMPTY_MESH",
                    severity=Severity.WARNING,
                    title="Empty Skinned Mesh",
                    summary=f"Mesh '{mesh_obj.name}' has 0 vertices.",
                    reason="An empty mesh contains no skinnable geometry.",
                    object_name=mesh_obj.name,
                )
            )
            continue

        bone_group_indices: dict[int, str] = {
            vg.index: vg.name
            for vg in mesh_obj.vertex_groups
            if vg.name in arm_bone_names
        }

        over_4_verts: list[int] = []
        dirty_over_4_verts: list[int] = []
        unweighted_verts: list[int] = []
        unnormalized_verts: list[int] = []
        invalid_weight_verts: list[int] = []
        weighted_non_deform_bones: set[str] = set()

        for v in mesh_data.vertices:
            bone_entries = [
                g for g in v.groups if g.group in bone_group_indices
            ]

            has_non_finite = False
            active_entries = []
            for g in bone_entries:
                if not math.isfinite(g.weight):
                    has_non_finite = True
                    continue
                if g.weight > _WEIGHT_THRESHOLD:
                    active_entries.append(g)

            if has_non_finite:
                invalid_weight_verts.append(v.index)

            for g in active_entries:
                bname = bone_group_indices[g.group]
                if bname in non_deform_names:
                    weighted_non_deform_bones.add(bname)

            if len(active_entries) > _MAX_INFLUENCES:
                over_4_verts.append(v.index)
            elif len(bone_entries) > _MAX_INFLUENCES:
                dirty_over_4_verts.append(v.index)

            total_weight = sum(g.weight for g in active_entries)
            if total_weight <= _WEIGHT_THRESHOLD:
                unweighted_verts.append(v.index)
            elif abs(total_weight - 1.0) > _NORM_TOLERANCE:
                unnormalized_verts.append(v.index)

        if invalid_weight_verts:
            findings.append(
                Finding(
                    check_id="CHK_INVALID_WEIGHTS",
                    severity=Severity.ERROR,
                    title="Corrupted (NaN/Infinite) Vertex Weights",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(invalid_weight_verts)} "
                        "vertex/vertices with NaN or infinite bone weights."
                    ),
                    reason=(
                        "Non-finite weights corrupt skinning data on export. Run "
                        "Weights > Clean and Normalize All."
                    ),
                    object_name=mesh_obj.name,
                    vertex_indices=tuple(invalid_weight_verts),
                )
            )

        # Mandatory Roblox General Spec: max 4 influences per vertex
        if over_4_verts:
            findings.append(
                Finding(
                    check_id="CHK_MAX_INFLUENCES",
                    severity=Severity.ERROR,
                    title="More Than 4 Bone Influences per Vertex",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(over_4_verts)} vertex/"
                        f"vertices influenced by more than 4 bones."
                    ),
                    reason=(
                        "Mandatory Roblox requirement: A vertex cannot be influenced "
                        "by more than 4 bones. Extra influences are dropped or "
                        "truncated on import. Use Weight Paint > Weights > Limit Total "
                        "(4) and Clean."
                    ),
                    object_name=mesh_obj.name,
                    vertex_indices=tuple(over_4_verts),
                )
            )
        else:
            findings.append(
                Finding(
                    check_id="CHK_MAX_INFLUENCES",
                    severity=Severity.PASS,
                    title="Max 4 Influences per Vertex",
                    summary=(
                        f"Mesh '{mesh_obj.name}': all {len(mesh_data.vertices)} "
                        "vertices have <= 4 active bone influences."
                    ),
                    reason="Satisfies Roblox's mandatory 4-bone-per-vertex limit.",
                    object_name=mesh_obj.name,
                )
            )

        if dirty_over_4_verts:
            findings.append(
                Finding(
                    check_id="CHK_DIRTY_INFLUENCE_SLOTS",
                    severity=Severity.WARNING,
                    title="Zero-Weight Bone Slots Above 4",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(dirty_over_4_verts)} vertex/"
                        "vertices assigned to > 4 bone groups when including near-zero "
                        "weights."
                    ),
                    reason=(
                        "Best practice: running Weights > Clean removes zero-weight "
                        "slots so weight painting stays predictable."
                    ),
                    object_name=mesh_obj.name,
                    vertex_indices=tuple(dirty_over_4_verts),
                )
            )

        # Best practice (Studio accepts unweighted vertices, e.g. rigid anchors,
        # though on characters/limbs it usually indicates missed painting).
        if unweighted_verts:
            findings.append(
                Finding(
                    check_id="CHK_UNWEIGHTED_VERTS",
                    severity=Severity.WARNING,
                    title="Unweighted Vertices in Skinned Mesh",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(unweighted_verts)} vertex/"
                        f"vertices (out of {len(mesh_data.vertices)}) with no "
                        "meaningful bone weights."
                    ),
                    reason=(
                        "Rigging best practice: unweighted vertices remain pinned in "
                        "place at rest pose during animation, which usually causes "
                        "stretched spikes unless intentionally static."
                    ),
                    object_name=mesh_obj.name,
                    vertex_indices=tuple(unweighted_verts),
                )
            )
        else:
            findings.append(
                Finding(
                    check_id="CHK_UNWEIGHTED_VERTS",
                    severity=Severity.PASS,
                    title="All Vertices Weighted",
                    summary=(
                        f"Mesh '{mesh_obj.name}': all {len(mesh_data.vertices)} "
                        "vertices have valid bone weights."
                    ),
                    reason="No stray unweighted vertices will stay frozen during animation.",
                    object_name=mesh_obj.name,
                )
            )

        if unnormalized_verts:
            findings.append(
                Finding(
                    check_id="CHK_UNNORMALIZED_WEIGHTS",
                    severity=Severity.WARNING,
                    title="Unnormalized Vertex Weights",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(unnormalized_verts)} vertex/"
                        "vertices whose bone weights do not sum to 1.0."
                    ),
                    reason=(
                        "Best practice: Roblox normalizes skin weights on import, so "
                        "unnormalized weights may deform differently in Studio than in "
                        "Blender. Run Weights > Normalize All."
                    ),
                    object_name=mesh_obj.name,
                    vertex_indices=tuple(unnormalized_verts),
                )
            )

        if weighted_non_deform_bones:
            bone_list = ", ".join(sorted(weighted_non_deform_bones)[:6])
            findings.append(
                Finding(
                    check_id="CHK_NON_DEFORM_WEIGHTED",
                    severity=Severity.WARNING,
                    title="Vertices Weighted to Non-Deform Bones",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has weights assigned to bones with "
                        f"'Deform' disabled: {bone_list}."
                    ),
                    reason=(
                        "If you export FBX with 'Only Deform Bones' enabled, weights "
                        "for non-deform bones will be omitted."
                    ),
                    object_name=mesh_obj.name,
                    bone_name=sorted(weighted_non_deform_bones)[0],
                )
            )

    return findings
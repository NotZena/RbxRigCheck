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
        weighted_non_deform_bones: set[str] = set()

        for v in mesh_data.vertices:
            bone_entries = [
                g for g in v.groups if g.group in bone_group_indices
            ]
            active_entries = [
                g for g in bone_entries if g.weight > _WEIGHT_THRESHOLD
            ]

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

        # Check 1: > 4 bone influences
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
                        "Roblox enforces a hard limit of 4 bone influences per vertex. "
                        "Extra influences are dropped or truncated on import, causing "
                        "unexpected skinning deformation. Use Weight Paint > Weights > "
                        "Limit Total (4) and Clean."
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
                    reason="Satisfies Roblox's 4-bone-per-vertex limit.",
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
                        "Although near-zero weights may be stripped on export, running "
                        "Weights > Clean keeps weight painting tidy and predictable."
                    ),
                    object_name=mesh_obj.name,
                    vertex_indices=tuple(dirty_over_4_verts),
                )
            )

        # Check 2: Unweighted vertices
        if unweighted_verts:
            findings.append(
                Finding(
                    check_id="CHK_UNWEIGHTED_VERTS",
                    severity=Severity.ERROR,
                    title="Unweighted Vertices in Skinned Mesh",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(unweighted_verts)} vertex/"
                        f"vertices (out of {len(mesh_data.vertices)}) with no "
                        "meaningful bone weights."
                    ),
                    reason=(
                        "Vertices with zero bone weight remain pinned in place at "
                        "rest pose while the rest of the rig moves, causing spikes "
                        "and torn geometry in Roblox animations."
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
                        "Roblox normalizes skin weights on import, so unnormalized "
                        "weights in Blender may deform differently in Studio than in "
                        "Blender's viewport. Run Weights > Normalize All."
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
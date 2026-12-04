import bpy

from ..results import Finding, Severity

_EPSILON = 1e-4
_WEIGHT_THRESHOLD = 1e-5


def _has_deform_descendant(bone: bpy.types.Bone) -> bool:
    if bone.use_deform:
        return True
    return any(_has_deform_descendant(child) for child in bone.children)


def check_root(
    arm_obj: bpy.types.Object,
    skinned_meshes: list[bpy.types.Object],
) -> list[Finding]:
    findings: list[Finding] = []
    bones = arm_obj.data.bones

    if len(bones) == 0:
        findings.append(
            Finding(
                check_id="CHK_ROOT_EXISTS",
                severity=Severity.ERROR,
                title="Armature Has No Bones",
                summary=f"Armature '{arm_obj.name}' contains 0 bones.",
                reason="Roblox cannot import an empty armature as a skinned rig.",
                object_name=arm_obj.name,
            )
        )
        return findings

    top_level_bones = [bone for bone in bones if bone.parent is None]
    skeleton_roots = [
        bone for bone in top_level_bones if _has_deform_descendant(bone)
    ]
    if not skeleton_roots:
        skeleton_roots = top_level_bones

    # Identify unambiguous root bone(s) without falsely flagging multi-root
    # custom hierarchies (e.g. separate LeftArm / RightArm top-level bones).
    named_top_roots = [
        bone for bone in top_level_bones if bone.name.lower() == "root"
    ]

    if len(skeleton_roots) > 1:
        names = ", ".join(b.name for b in skeleton_roots[:6])
        findings.append(
            Finding(
                check_id="CHK_ROOT_SINGLE",
                severity=Severity.WARNING,
                title="Multiple Top-Level Skeleton Roots",
                summary=(
                    f"Found {len(skeleton_roots)} top-level skeleton roots ({names})."
                ),
                reason=(
                    "Custom Roblox rigs import most reliably with a single shared "
                    "root bone at (0, 0, 0). Multiple top-level roots are allowed "
                    "for custom setups, so per-root position/weight checks are only "
                    "enforced if a top-level bone is named 'Root'."
                ),
                object_name=arm_obj.name,
            )
        )

    if len(skeleton_roots) == 1:
        roots_to_check = skeleton_roots
    else:
        roots_to_check = named_top_roots

    if not roots_to_check:
        return findings

    # Root bone position (best practice per Roblox General Specifications: "should be 0, 0, 0")
    position_ok = True
    for root in roots_to_check:
        local_head = root.head_local
        world_head = arm_obj.matrix_world @ local_head

        if local_head.length > _EPSILON:
            position_ok = False
            findings.append(
                Finding(
                    check_id="CHK_ROOT_POSITION",
                    severity=Severity.WARNING,
                    title="Root Bone Head Not at (0, 0, 0)",
                    summary=(
                        f"Root bone '{root.name}' head is at Armature space "
                        f"({local_head.x:.4f}, {local_head.y:.4f}, {local_head.z:.4f})."
                    ),
                    reason=(
                        "Best practice: Roblox's general modeling specification states "
                        "the root bone should be set to (0, 0, 0). Studio still imports "
                        "offset roots, but the character pivot will be shifted."
                    ),
                    object_name=arm_obj.name,
                    bone_name=root.name,
                )
            )
        elif world_head.length > _EPSILON:
            position_ok = False
            findings.append(
                Finding(
                    check_id="CHK_ROOT_WORLD_POSITION",
                    severity=Severity.WARNING,
                    title="Root Bone Offset in World Space",
                    summary=(
                        f"Root bone '{root.name}' is at (0, 0, 0) locally, but "
                        f"'{arm_obj.name}' object transform moves it to "
                        f"({world_head.x:.4f}, {world_head.y:.4f}, {world_head.z:.4f}) "
                        "in World space."
                    ),
                    reason=(
                        "Keep both the Armature object origin and the root bone head "
                        "at (0, 0, 0) so world-space FBX export aligns cleanly."
                    ),
                    object_name=arm_obj.name,
                    bone_name=root.name,
                )
            )

    if position_ok:
        root_label = roots_to_check[0].name
        findings.append(
            Finding(
                check_id="CHK_ROOT_POSITION",
                severity=Severity.PASS,
                title="Root Bone Positioned at (0, 0, 0)",
                summary=f"Root bone '{root_label}' head is at (0, 0, 0).",
                reason="Matches Roblox's root joint placement specification.",
                object_name=arm_obj.name,
                bone_name=root_label,
            )
        )

    # Root bone vertex weights (mandatory Roblox General Specification)
    root_weight_hits = False
    for mesh_obj in skinned_meshes:
        mesh_data = mesh_obj.data
        for root in roots_to_check:
            vgroup = mesh_obj.vertex_groups.get(root.name)
            if vgroup is None:
                continue
            group_idx = vgroup.index
            weighted_verts = [
                v.index
                for v in mesh_data.vertices
                if any(
                    g.group == group_idx and g.weight > _WEIGHT_THRESHOLD
                    for g in v.groups
                )
            ]
            if weighted_verts:
                root_weight_hits = True
                findings.append(
                    Finding(
                        check_id="CHK_ROOT_WEIGHTS",
                        severity=Severity.ERROR,
                        title="Vertices Weighted to Root Bone",
                        summary=(
                            f"Mesh '{mesh_obj.name}' has {len(weighted_verts)} vertex/"
                            f"vertices influenced by root bone '{root.name}'."
                        ),
                        reason=(
                            "Mandatory Roblox requirement: Do not apply vertex "
                            "influences to the Root bone or joint. Studio drops root "
                            "weights on import or produces broken root deformation."
                        ),
                        object_name=mesh_obj.name,
                        bone_name=root.name,
                        vertex_indices=tuple(weighted_verts),
                    )
                )

    if not root_weight_hits:
        findings.append(
            Finding(
                check_id="CHK_ROOT_WEIGHTS",
                severity=Severity.PASS,
                title="No Root Bone Influences",
                summary="No vertices are weighted to the root bone.",
                reason="Complies with Roblox's mandatory no-root-influence rule.",
                object_name=arm_obj.name,
            )
        )

    return findings
import bpy

from ..results import Finding, Severity

_EPSILON = 1e-4
_WEIGHT_THRESHOLD = 1e-5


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

    root_bones = [bone for bone in bones if bone.parent is None]
    if len(root_bones) > 1:
        names = ", ".join(b.name for b in root_bones[:6])
        findings.append(
            Finding(
                check_id="CHK_ROOT_SINGLE",
                severity=Severity.WARNING,
                title="Multiple Top-Level Root Bones",
                summary=(
                    f"Found {len(root_bones)} bones with no parent ({names}). "
                    "Expected a single root bone."
                ),
                reason=(
                    "Custom Roblox rigs import most reliably with a single root bone "
                    "at the top of the hierarchy. Disconnected top-level bones can "
                    "cause unexpected root ordering in Roblox Studio."
                ),
                object_name=arm_obj.name,
            )
        )

    # Check 5: Root bone position at (0, 0, 0)
    position_ok = True
    for root in root_bones:
        local_head = root.head_local
        world_head = arm_obj.matrix_world @ local_head

        if local_head.length > _EPSILON:
            position_ok = False
            findings.append(
                Finding(
                    check_id="CHK_ROOT_POSITION",
                    severity=Severity.ERROR,
                    title="Root Bone Head Not at (0, 0, 0)",
                    summary=(
                        f"Root bone '{root.name}' head is at Armature space "
                        f"({local_head.x:.4f}, {local_head.y:.4f}, {local_head.z:.4f})."
                    ),
                    reason=(
                        "Roblox's general modeling specification states the root bone "
                        "should always be positioned at (0, 0, 0). An offset root "
                        "shifts the imported character's pivot and root transform."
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
                        "at (0, 0, 0) so world-space FBX export aligns with Studio."
                    ),
                    object_name=arm_obj.name,
                    bone_name=root.name,
                )
            )

    if position_ok:
        root_label = root_bones[0].name if len(root_bones) == 1 else "all root bones"
        findings.append(
            Finding(
                check_id="CHK_ROOT_POSITION",
                severity=Severity.PASS,
                title="Root Bone Positioned at (0, 0, 0)",
                summary=f"Root bone '{root_label}' head is at (0, 0, 0).",
                reason="Matches Roblox's root joint placement specification.",
                object_name=arm_obj.name,
                bone_name=root_bones[0].name if len(root_bones) == 1 else "",
            )
        )

    # Check 3: Root bone vertex weights
    # Check both top-level root bones and any bone explicitly named 'Root' or
    # 'HumanoidRootNode' in case a hybrid rig includes one.
    prohibited_root_names: list[str] = []
    for root in root_bones:
        prohibited_root_names.append(root.name)
    for explicit_name in ("Root", "HumanoidRootNode"):
        if explicit_name in bones and explicit_name not in prohibited_root_names:
            prohibited_root_names.append(explicit_name)

    root_weight_hits = False
    for mesh_obj in skinned_meshes:
        mesh_data = mesh_obj.data
        for bone_name in prohibited_root_names:
            vgroup = mesh_obj.vertex_groups.get(bone_name)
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
                            f"vertices influenced by root bone '{bone_name}'."
                        ),
                        reason=(
                            "Roblox specifications explicitly prohibit applying vertex "
                            "influences to the Root bone/joint. Studio either drops "
                            "root weights on import or produces broken deformation."
                        ),
                        object_name=mesh_obj.name,
                        bone_name=bone_name,
                        vertex_indices=tuple(weighted_verts),
                    )
                )

    if not root_weight_hits:
        findings.append(
            Finding(
                check_id="CHK_ROOT_WEIGHTS",
                severity=Severity.PASS,
                title="No Root Bone Influences",
                summary="No vertices are weighted to root bone(s).",
                reason="Complies with Roblox's no-root-influence rule.",
                object_name=arm_obj.name,
            )
        )

    return findings
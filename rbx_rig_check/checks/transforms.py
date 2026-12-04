import bpy

from ..results import Finding, Severity

_EPSILON = 1e-4


def _is_unit_scale(scale) -> bool:
    return all(abs(component - 1.0) <= _EPSILON for component in scale)


def _has_rotation(obj: bpy.types.Object) -> bool:
    # matrix_basis decomposes local object rotation uniformly across Euler,
    # Quaternion, and Axis-Angle rotation modes.
    return obj.matrix_basis.to_quaternion().angle > _EPSILON


def _has_location(obj: bpy.types.Object) -> bool:
    return obj.location.length > _EPSILON


def check_transforms(
    arm_obj: bpy.types.Object,
    related_meshes: list[bpy.types.Object],
) -> list[Finding]:
    findings: list[Finding] = []
    has_object_issue = False

    # 1. Armature object transforms
    arm_scale = arm_obj.scale
    arm_rot = _has_rotation(arm_obj)
    if not _is_unit_scale(arm_scale) or arm_rot:
        has_object_issue = True
        findings.append(
            Finding(
                check_id="CHK_TRANSFORMS_ARMATURE",
                severity=Severity.ERROR,
                title="Unapplied Armature Object Transforms",
                summary=(
                    f"Armature '{arm_obj.name}' has non-default scale "
                    f"({arm_scale.x:.3f}, {arm_scale.y:.3f}, {arm_scale.z:.3f}) "
                    f"or rotation."
                ),
                reason=(
                    "Roblox requires frozen object transforms (Scale 1, 1, 1 and "
                    "Rotation 0, 0, 0). Unapplied scale or rotation on an Armature "
                    "frequently flips axes, distorts bone proportions, or collapses "
                    "meshes on FBX import. Apply transforms (Ctrl+A) in Object Mode."
                ),
                object_name=arm_obj.name,
            )
        )

    if _has_location(arm_obj):
        has_object_issue = True
        findings.append(
            Finding(
                check_id="CHK_TRANSFORMS_ARMATURE_LOC",
                severity=Severity.WARNING,
                title="Non-Zero Armature Object Location",
                summary=(
                    f"Armature '{arm_obj.name}' is located at "
                    f"({arm_obj.location.x:.3f}, {arm_obj.location.y:.3f}, "
                    f"{arm_obj.location.z:.3f}) instead of (0, 0, 0)."
                ),
                reason=(
                    "Keeping the Armature object origin at world (0, 0, 0) avoids "
                    "unexpected pivot offsets when importing into Roblox Studio."
                ),
                object_name=arm_obj.name,
            )
        )

    # 2. Related mesh object transforms
    for mesh_obj in related_meshes:
        m_scale = mesh_obj.scale
        m_rot = _has_rotation(mesh_obj)
        if not _is_unit_scale(m_scale) or m_rot:
            has_object_issue = True
            findings.append(
                Finding(
                    check_id="CHK_TRANSFORMS_MESH",
                    severity=Severity.ERROR,
                    title="Unapplied Mesh Object Transforms",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has non-default scale "
                        f"({m_scale.x:.3f}, {m_scale.y:.3f}, {m_scale.z:.3f}) "
                        f"or rotation."
                    ),
                    reason=(
                        "Skinned meshes with unapplied scale or rotation relative to "
                        "their Armature can deform incorrectly or invert normals upon "
                        "FBX export to Roblox. Apply Scale & Rotation (Ctrl+A)."
                    ),
                    object_name=mesh_obj.name,
                )
            )
        elif _has_location(mesh_obj):
            has_object_issue = True
            findings.append(
                Finding(
                    check_id="CHK_TRANSFORMS_MESH_LOC",
                    severity=Severity.WARNING,
                    title="Non-Zero Mesh Object Location",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has a non-zero local location "
                        f"({mesh_obj.location.x:.3f}, {mesh_obj.location.y:.3f}, "
                        f"{mesh_obj.location.z:.3f})."
                    ),
                    reason=(
                        "A skinned mesh whose origin differs from its Armature origin "
                        "can introduce subtle pivot or bounding-box offsets in Studio."
                    ),
                    object_name=mesh_obj.name,
                )
            )

    if not has_object_issue:
        findings.append(
            Finding(
                check_id="CHK_TRANSFORMS_OBJECT",
                severity=Severity.PASS,
                title="Object Rest Transforms Frozen",
                summary=(
                    f"Armature '{arm_obj.name}' and {len(related_meshes)} related "
                    f"mesh(es) have Scale (1, 1, 1), Rotation (0, 0, 0), and Origin (0, 0, 0)."
                ),
                reason="Frozen object transforms export predictably to Roblox FBX.",
                object_name=arm_obj.name,
            )
        )

    # 3. Pose Mode residual transforms
    # Note: In Blender, EditBones do not store scale or rotation values (only head,
    # tail, and roll). Unintended bone offsets before export live in Pose Mode.
    posed_bones: list[str] = []
    for pbone in arm_obj.pose.bones:
        loc_delta = pbone.location.length
        rot_delta = pbone.matrix_basis.to_quaternion().angle
        scale_delta = max(abs(s - 1.0) for s in pbone.scale)
        if loc_delta > _EPSILON or rot_delta > _EPSILON or scale_delta > _EPSILON:
            posed_bones.append(pbone.name)

    if posed_bones:
        preview = ", ".join(posed_bones[:6])
        if len(posed_bones) > 6:
            preview += f", ... (+{len(posed_bones) - 6} more)"
        rest_masked = arm_obj.data.pose_position == "REST"
        mask_note = (
            " (currently hidden in viewport because Pose Position is set to Rest)"
            if rest_masked
            else ""
        )
        findings.append(
            Finding(
                check_id="CHK_TRANSFORMS_POSE",
                severity=Severity.WARNING,
                title="Non-Rest Pose Mode Transforms Active",
                summary=(
                    f"{len(posed_bones)} bone(s) have non-zero Pose Mode transforms"
                    f"{mask_note}: {preview}."
                ),
                reason=(
                    "Exporting a rig while bones are posed—or mistaking Pose Mode for "
                    "Rest Pose—can cause mismatched rest/animation frames in Studio. "
                    "Clear Pose Transforms (Alt+G, Alt+R, Alt+S) unless intentionally "
                    "exporting a pose or animation."
                ),
                object_name=arm_obj.name,
                bone_name=posed_bones[0],
            )
        )
    else:
        findings.append(
            Finding(
                check_id="CHK_TRANSFORMS_POSE",
                severity=Severity.PASS,
                title="Pose Bones at Rest",
                summary="All Pose Bones are at default rest transforms.",
                reason="No accidental Pose Mode offsets will affect bind-pose export.",
                object_name=arm_obj.name,
            )
        )

    return findings
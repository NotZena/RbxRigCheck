from dataclasses import dataclass

import bpy

from ..results import Finding, Severity


@dataclass(frozen=True)
class MeshRelation:
    mesh_obj: bpy.types.Object
    is_child: bool
    has_target_armature_mod: bool
    is_selected: bool
    matching_bone_group_count: int


def check_relationships(
    arm_obj: bpy.types.Object,
    relations: list[MeshRelation],
) -> tuple[list[Finding], list[bpy.types.Object]]:
    """
    Validates Armature modifiers (Check 6) and Mesh-to-Armature links (Check 7).

    Returns (findings, skinned_meshes_for_weight_and_root_checks).
    """
    findings: list[Finding] = []
    skinned_meshes: list[bpy.types.Object] = []

    if not relations:
        findings.append(
            Finding(
                check_id="CHK_REL_NO_MESHES",
                severity=Severity.WARNING,
                title="No Meshes Linked to Armature",
                summary=(
                    f"No meshes in the active scene are parented to or targeting "
                    f"Armature '{arm_obj.name}'."
                ),
                reason=(
                    "Expected if this is an animation-only armature. Otherwise, "
                    "parent your skinned mesh to the Armature with an Armature "
                    "modifier."
                ),
                object_name=arm_obj.name,
            )
        )
        return findings, skinned_meshes

    arm_bone_names = {bone.name for bone in arm_obj.data.bones}

    for rel in relations:
        mesh_obj = rel.mesh_obj
        arm_mods = [m for m in mesh_obj.modifiers if m.type == "ARMATURE"]
        other_mods = [m for m in mesh_obj.modifiers if m.type != "ARMATURE"]

        if rel.is_child and mesh_obj.parent_type == "BONE":
            findings.append(
                Finding(
                    check_id="CHK_REL_BONE_PARENT",
                    severity=Severity.WARNING,
                    title="Mesh Parented Directly to Individual Bone",
                    summary=(
                        f"Mesh '{mesh_obj.name}' is rigidly parented to bone "
                        f"'{mesh_obj.parent_bone}' instead of using an Armature modifier."
                    ),
                    reason=(
                        "Export best practice: for skinned rigs, Roblox expects meshes "
                        "parented to the Armature object with an Armature modifier and "
                        "vertex weights."
                    ),
                    object_name=mesh_obj.name,
                    bone_name=mesh_obj.parent_bone,
                )
            )
            continue

        if not rel.is_child and not rel.has_target_armature_mod:
            if rel.matching_bone_group_count > 0:
                findings.append(
                    Finding(
                        check_id="CHK_REL_UNLINKED_MATCHING_MESH",
                        severity=Severity.WARNING,
                        title="Selected Mesh Has Matching Bone Groups but No Link",
                        summary=(
                            f"Selected mesh '{mesh_obj.name}' has "
                            f"{rel.matching_bone_group_count} vertex group(s) matching "
                            f"'{arm_obj.name}', but is neither parented to it nor "
                            "deformed by an Armature modifier targeting it."
                        ),
                        reason=(
                            "Blender Export: without an Armature modifier (and Armature "
                            "parenting), FBX export will not bind this mesh's vertex "
                            "weights to the rig."
                        ),
                        object_name=mesh_obj.name,
                    )
                )
            else:
                findings.append(
                    Finding(
                        check_id="CHK_REL_UNRELATED_SELECTED",
                        severity=Severity.WARNING,
                        title="Selected Mesh Has No Relationship to Armature",
                        summary=(
                            f"Selected mesh '{mesh_obj.name}' has no parent link, "
                            "Armature modifier, or matching bone vertex groups for "
                            f"'{arm_obj.name}'."
                        ),
                        reason=(
                            "If this mesh belongs to the rig, bind it to the Armature. "
                            "Otherwise, deselect it or uncheck 'Include Selected Meshes'."
                        ),
                        object_name=mesh_obj.name,
                    )
                )
            continue

        valid_target_mod_found = False

        if not arm_mods:
            # Error only if skinning intent exists (bone vertex groups present);
            # otherwise warn that a child mesh has no Armature modifier.
            has_skin_groups = rel.matching_bone_group_count > 0
            findings.append(
                Finding(
                    check_id="CHK_MOD_MISSING",
                    severity=Severity.ERROR if has_skin_groups else Severity.WARNING,
                    title="Missing Armature Modifier",
                    summary=(
                        f"Mesh '{mesh_obj.name}' is parented to '{arm_obj.name}' "
                        "but has no Armature modifier."
                    ),
                    reason=(
                        "Blender Export: Blender's FBX exporter requires an Armature "
                        "modifier pointing to the Armature to export skin weights."
                        if has_skin_groups
                        else "Child mesh has no bone vertex groups and no Armature "
                        "modifier (okay only if intentionally rigid/unskinned)."
                    ),
                    object_name=mesh_obj.name,
                )
            )
        else:
            if len(arm_mods) > 1:
                findings.append(
                    Finding(
                        check_id="CHK_MOD_MULTIPLE",
                        severity=Severity.WARNING,
                        title="Multiple Armature Modifiers",
                        summary=(
                            f"Mesh '{mesh_obj.name}' has {len(arm_mods)} Armature "
                            "modifiers. Expected 1."
                        ),
                        reason=(
                            "Multiple Armature modifiers on one mesh can cause "
                            "double-deformation or ambiguous export behavior."
                        ),
                        object_name=mesh_obj.name,
                    )
                )

            for mod in arm_mods:
                if mod.object is None:
                    findings.append(
                        Finding(
                            check_id="CHK_MOD_EMPTY_TARGET",
                            severity=Severity.ERROR,
                            title="Armature Modifier Has No Target",
                            summary=(
                                f"Armature modifier '{mod.name}' on '{mesh_obj.name}' "
                                "has an empty Object field."
                            ),
                            reason=(
                                "Blender Export: an Armature modifier with no target "
                                "Armature will not export skinning data."
                            ),
                            object_name=mesh_obj.name,
                        )
                    )
                elif mod.object != arm_obj:
                    findings.append(
                        Finding(
                            check_id="CHK_MOD_WRONG_TARGET",
                            severity=Severity.ERROR,
                            title="Armature Modifier Targets Different Armature",
                            summary=(
                                f"Modifier '{mod.name}' on '{mesh_obj.name}' targets "
                                f"'{mod.object.name}' instead of '{arm_obj.name}'."
                            ),
                            reason=(
                                "Blender Export: parenting a mesh to one Armature while "
                                "deforming it with another breaks export hierarchy."
                            ),
                            object_name=mesh_obj.name,
                        )
                    )
                else:
                    mod_valid = True
                    if not mod.use_vertex_groups:
                        mod_valid = False
                        findings.append(
                            Finding(
                                check_id="CHK_MOD_NO_VGROUPS",
                                severity=Severity.ERROR,
                                title="Armature Modifier 'Vertex Groups' Disabled",
                                summary=(
                                    f"Modifier '{mod.name}' on '{mesh_obj.name}' has "
                                    "'Vertex Groups' turned off."
                                ),
                                reason=(
                                    "Blender Export: Roblox skinning relies on vertex "
                                    "group weights. With 'Vertex Groups' disabled, "
                                    "skin weights will not bind or export."
                                ),
                                object_name=mesh_obj.name,
                            )
                        )
                    if mod.use_bone_envelopes:
                        findings.append(
                            Finding(
                                check_id="CHK_MOD_ENVELOPES",
                                severity=Severity.WARNING,
                                title="Armature Modifier Uses Bone Envelopes",
                                summary=(
                                    f"Modifier '{mod.name}' on '{mesh_obj.name}' has "
                                    "'Bone Envelopes' enabled."
                                ),
                                reason=(
                                    "Best practice: Roblox does not import Blender "
                                    "bone envelope falloffs. Disable Bone Envelopes so "
                                    "viewport deformation matches Studio."
                                ),
                                object_name=mesh_obj.name,
                            )
                        )
                    if not mod.show_viewport:
                        findings.append(
                            Finding(
                                check_id="CHK_MOD_DISABLED_VIEWPORT",
                                severity=Severity.WARNING,
                                title="Armature Modifier Hidden in Viewport",
                                summary=(
                                    f"Modifier '{mod.name}' on '{mesh_obj.name}' has "
                                    "viewport display disabled."
                                ),
                                reason=(
                                    "Best practice: keep the Armature modifier enabled "
                                    "in the viewport to verify deformations before export."
                                ),
                                object_name=mesh_obj.name,
                            )
                        )

                    if mod_valid:
                        valid_target_mod_found = True

            if valid_target_mod_found:
                findings.append(
                    Finding(
                        check_id="CHK_MOD_CONFIG",
                        severity=Severity.PASS,
                        title="Armature Modifier Configured",
                        summary=(
                            f"Mesh '{mesh_obj.name}' has a valid Armature modifier "
                            f"targeting '{arm_obj.name}'."
                        ),
                        reason="Vertex-group skinning is properly bound for export.",
                        object_name=mesh_obj.name,
                    )
                )

        if rel.has_target_armature_mod and not rel.is_child:
            findings.append(
                Finding(
                    check_id="CHK_REL_NOT_PARENTED",
                    severity=Severity.WARNING,
                    title="Skinned Mesh Not Parented to Armature",
                    summary=(
                        f"Mesh '{mesh_obj.name}' targets '{arm_obj.name}' via a "
                        "modifier, but is not directly parented to it."
                    ),
                    reason=(
                        "Export best practice: Roblox's Blender guides parent skinned "
                        "meshes directly to the Armature so hierarchy export stays "
                        "unified."
                    ),
                    object_name=mesh_obj.name,
                )
            )
        elif rel.is_child and valid_target_mod_found:
            findings.append(
                Finding(
                    check_id="CHK_REL_LINK",
                    severity=Severity.PASS,
                    title="Mesh-to-Armature Relationship Valid",
                    summary=(
                        f"Mesh '{mesh_obj.name}' is parented to and deformed by "
                        f"'{arm_obj.name}'."
                    ),
                    reason="Clean parent + modifier relationship for Roblox FBX export.",
                    object_name=mesh_obj.name,
                )
            )

        if other_mods:
            mod_names = ", ".join(m.name for m in other_mods[:5])
            findings.append(
                Finding(
                    check_id="CHK_MOD_UNAPPLIED_EXTRA",
                    severity=Severity.WARNING,
                    title="Unapplied Non-Armature Modifiers",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(other_mods)} unapplied "
                        f"modifier(s): {mod_names}."
                    ),
                    reason=(
                        "Export best practice: apply or remove non-Armature modifiers "
                        "(Mirror, Subsurf, Solidify, etc.) before exporting."
                    ),
                    object_name=mesh_obj.name,
                )
            )

        orphaned_groups = [
            vg.name for vg in mesh_obj.vertex_groups if vg.name not in arm_bone_names
        ]
        if orphaned_groups and rel.matching_bone_group_count > 0:
            preview = ", ".join(orphaned_groups[:6])
            findings.append(
                Finding(
                    check_id="CHK_REL_ORPHAN_VGROUPS",
                    severity=Severity.WARNING,
                    title="Vertex Groups Not Matching Any Bone",
                    summary=(
                        f"Mesh '{mesh_obj.name}' has {len(orphaned_groups)} vertex "
                        f"group(s) that match no bone in '{arm_obj.name}': {preview}."
                    ),
                    reason=(
                        "Leftover or mismatched vertex group names will not bind to "
                        "this rig on export."
                    ),
                    object_name=mesh_obj.name,
                )
            )

        # Only run weight/root checks on meshes actually intending to skin to arm_obj
        # (avoids cascading weight errors if a child mesh targets a different armature).
        if rel.has_target_armature_mod or (
            rel.is_child
            and mesh_obj.parent_type == "OBJECT"
            and not arm_mods
            and rel.matching_bone_group_count > 0
        ):
            skinned_meshes.append(mesh_obj)

    return findings, skinned_meshes
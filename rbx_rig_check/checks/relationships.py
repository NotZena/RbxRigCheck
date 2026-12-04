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
    Validates Check 6 (Armature modifiers) and Check 7 (Mesh-to-Armature links).

    Returns (findings, skinned_meshes_for_weight_and_root_checks).
    """
    findings: list[Finding] = []
    skinned_meshes: list[bpy.types.Object] = []

    if not relations:
        findings.append(
            Finding(
                check_id="CHK_REL_NO_MESHES",
                severity=Severity.ERROR,
                title="No Meshes Linked to Armature",
                summary=(
                    f"No meshes are parented to or targeting Armature "
                    f"'{arm_obj.name}'."
                ),
                reason=(
                    "A skinned rig needs at least one mesh parented to the Armature "
                    "and deformed by an Armature modifier referencing it."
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

        # Check 7a: Bone-parented rigid mesh vs skinned Armature relationship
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
                        "For custom skinned rigs, Roblox expects meshes to be parented "
                        "to the Armature object with an Armature modifier and vertex "
                        "weights. Rigid bone-parenting can skip skinning or produce "
                        "unexpected hierarchy results on import."
                    ),
                    object_name=mesh_obj.name,
                    bone_name=mesh_obj.parent_bone,
                )
            )
            continue

        # Check 7b: Selected mesh with no link to the intended Armature
        if not rel.is_child and not rel.has_target_armature_mod:
            if rel.matching_bone_group_count > 0:
                findings.append(
                    Finding(
                        check_id="CHK_REL_UNLINKED_MATCHING_MESH",
                        severity=Severity.ERROR,
                        title="Mesh Has Matching Bone Groups but No Armature Link",
                        summary=(
                            f"Selected mesh '{mesh_obj.name}' has "
                            f"{rel.matching_bone_group_count} vertex group(s) matching "
                            f"'{arm_obj.name}', but is neither parented to it nor "
                            "configured with an Armature modifier targeting it."
                        ),
                        reason=(
                            "Without a valid Armature modifier (and Armature parenting), "
                            "Blender will not export skin weights connecting this mesh "
                            "to the rig."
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
                            "If this mesh is meant to be part of the rig, parent it to "
                            "the Armature with an Armature modifier and assign weights. "
                            "Otherwise, deselect it or uncheck 'Include Selected Meshes'."
                        ),
                        object_name=mesh_obj.name,
                    )
                )
            continue

        # Check 6: Armature modifier presence and configuration
        valid_target_mod_found = False

        if not arm_mods:
            findings.append(
                Finding(
                    check_id="CHK_MOD_MISSING",
                    severity=Severity.ERROR,
                    title="Missing Armature Modifier",
                    summary=(
                        f"Mesh '{mesh_obj.name}' is parented to '{arm_obj.name}' "
                        "but has no Armature modifier."
                    ),
                    reason=(
                        "Blender's FBX exporter requires an Armature modifier pointing "
                        "to the Armature object to export skinning deformation."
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
                            "Multiple Armature modifiers on a single mesh can cause "
                            "confusing double-deformation or ambiguous export behavior."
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
                                "An Armature modifier with no target Armature does not "
                                "deform the mesh or export skinning data."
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
                                "Parenting a mesh to one Armature while deforming it "
                                "with another creates mismatched exports in Roblox Studio."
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
                                    "Roblox skinning relies exclusively on vertex group "
                                    "weights. With 'Vertex Groups' disabled, skin "
                                    "weights will not bind or export properly."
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
                                    "Roblox does not support Blender bone envelope "
                                    "falloffs. Disable Bone Envelopes and rely solely on "
                                    "Vertex Groups so viewport deformation matches Studio."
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
                                    "Keep the Armature modifier enabled in the viewport "
                                    "to verify deformations before exporting."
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

        # Check 7c: Modifier present without parent relationship
        if rel.has_target_armature_mod and not rel.is_child:
            findings.append(
                Finding(
                    check_id="CHK_REL_NOT_PARENTED",
                    severity=Severity.WARNING,
                    title="Skinned Mesh Not Parented to Armature",
                    summary=(
                        f"Mesh '{mesh_obj.name}' targets '{arm_obj.name}' via a "
                        "modifier, but is not parented to it."
                    ),
                    reason=(
                        "Roblox's Blender rigging guides expect skinned meshes to be "
                        "parented to the Armature object so hierarchy selection and "
                        "FBX export stay unified."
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

        # Unapplied non-Armature modifiers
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
                        "Roblox's Blender export documentation recommends applying or "
                        "removing non-Armature modifiers (Mirror, Subsurf, Solidify, "
                        "etc.) before exporting so vertex counts and weights match."
                    ),
                    object_name=mesh_obj.name,
                )
            )

        # Orphaned vertex groups not matching any bone in the Armature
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
                        "Mismatched or leftover vertex group names (for example after "
                        "renaming bones) will not bind to the rig on export."
                    ),
                    object_name=mesh_obj.name,
                )
            )

        # Include in weight/root checks if it is bound or explicitly parented as skinnable
        if rel.has_target_armature_mod or (
            rel.is_child and mesh_obj.parent_type == "OBJECT"
        ):
            skinned_meshes.append(mesh_obj)

    return findings, skinned_meshes
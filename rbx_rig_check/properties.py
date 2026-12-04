import bpy


def _poll_armature(self, obj: bpy.types.Object) -> bool:
    return obj is not None and obj.type == "ARMATURE"


class RBXRIGCHECK_FindingItem(bpy.types.PropertyGroup):
    check_id: bpy.props.StringProperty(name="Check ID")
    severity: bpy.props.StringProperty(name="Severity")
    title: bpy.props.StringProperty(name="Title")
    summary: bpy.props.StringProperty(name="Summary")
    reason: bpy.props.StringProperty(name="Reason")
    object_name: bpy.props.StringProperty(name="Object")
    bone_name: bpy.props.StringProperty(name="Bone")
    vertex_preview: bpy.props.StringProperty(name="Vertices")
    expanded: bpy.props.BoolProperty(
        name="Show Details",
        description="Expand why this check matters for Roblox",
        default=False,
    )


class RBXRIGCHECK_SceneProperties(bpy.types.PropertyGroup):
    target_armature: bpy.props.PointerProperty(
        name="Armature",
        description="Target Armature to inspect for Roblox compatibility",
        type=bpy.types.Object,
        poll=_poll_armature,
    )
    include_selected_meshes: bpy.props.BoolProperty(
        name="Include Selected Meshes",
        description=(
            "Also inspect selected meshes in the scene that are not yet parented "
            "or linked via an Armature modifier"
        ),
        default=False,
    )
    show_passing: bpy.props.BoolProperty(
        name="Show Passing Checks",
        description="Display PASS results alongside errors and warnings",
        default=True,
    )
    has_scanned: bpy.props.BoolProperty(default=False)
    scanned_armature_name: bpy.props.StringProperty(default="")
    error_count: bpy.props.IntProperty(default=0)
    warning_count: bpy.props.IntProperty(default=0)
    pass_count: bpy.props.IntProperty(default=0)
    findings: bpy.props.CollectionProperty(type=RBXRIGCHECK_FindingItem)
import bpy

from .scanner import scan_rig


class RBXRIGCHECK_OT_scan(bpy.types.Operator):
    bl_idname = "rbx_rig_check.scan"
    bl_label = "Scan Rig"
    bl_description = (
        "Inspect the selected Armature and related meshes for Roblox "
        "compatibility issues (read-only)"
    )
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        props = getattr(context.scene, "rbx_rig_check", None)
        if props is None:
            return False
        return (
            props.target_armature is not None
            and props.target_armature.type == "ARMATURE"
        )

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.rbx_rig_check
        arm_obj = props.target_armature

        if arm_obj is None or arm_obj.type != "ARMATURE":
            self.report({"ERROR"}, "Select a valid Armature object to scan.")
            return {"CANCELLED"}

        report = scan_rig(
            scene=context.scene,
            arm_obj=arm_obj,
            include_selected_meshes=props.include_selected_meshes,
            view_layer=context.view_layer,
        )

        props.findings.clear()
        for finding in report.findings:
            item = props.findings.add()
            item.check_id = finding.check_id
            item.severity = finding.severity.value
            item.title = finding.title
            item.summary = finding.summary
            item.reason = finding.reason
            item.object_name = finding.object_name
            item.bone_name = finding.bone_name
            item.vertex_preview = finding.format_vertex_preview()
            item.expanded = finding.severity.value == "ERROR"

        props.has_scanned = True
        props.scanned_armature_name = report.armature_name
        props.error_count = report.error_count
        props.warning_count = report.warning_count
        props.pass_count = report.pass_count

        self.report(
            {"INFO"},
            (
                f"RbxRigCheck '{report.armature_name}': "
                f"{report.error_count} error(s), "
                f"{report.warning_count} warning(s), "
                f"{report.pass_count} passed."
            ),
        )
        return {"FINISHED"}


class RBXRIGCHECK_OT_clear(bpy.types.Operator):
    bl_idname = "rbx_rig_check.clear"
    bl_label = "Clear Results"
    bl_description = "Clear the current RbxRigCheck report"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.rbx_rig_check
        props.findings.clear()
        props.has_scanned = False
        props.scanned_armature_name = ""
        props.error_count = 0
        props.warning_count = 0
        props.pass_count = 0
        return {"FINISHED"}


class RBXRIGCHECK_OT_select_object(bpy.types.Operator):
    bl_idname = "rbx_rig_check.select_object"
    bl_label = "Select Object"
    bl_description = "Select the object referenced by this finding in the viewport"
    bl_options = {"REGISTER"}

    object_name: bpy.props.StringProperty(name="Object Name")

    def execute(self, context: bpy.types.Context) -> set[str]:
        if not self.object_name:
            return {"CANCELLED"}

        view_layer = context.view_layer
        target_obj = view_layer.objects.get(self.object_name)
        if target_obj is None:
            self.report(
                {"WARNING"},
                f"Object '{self.object_name}' is missing or in an excluded collection.",
            )
            return {"CANCELLED"}

        if context.mode != "OBJECT" and context.active_object is not None:
            bpy.ops.object.mode_set(mode="OBJECT")

        for obj in view_layer.objects:
            obj.select_set(False)

        target_obj.select_set(True)
        view_layer.objects.active = target_obj
        return {"FINISHED"}
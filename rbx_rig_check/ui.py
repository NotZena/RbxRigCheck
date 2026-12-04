import bpy

_SEVERITY_ICONS = {
    "ERROR": "CANCEL",
    "WARNING": "ERROR",
    "PASS": "CHECKMARK",
}


def _calc_wrap_width(context: bpy.types.Context) -> int:
    region = getattr(context, "region", None)
    width = region.width if region is not None else 280
    ui_scale = getattr(context.preferences.system, "ui_scale", 1.0) or 1.0
    effective_px = (width / ui_scale) - 52
    return max(26, int(effective_px / 7.2))


def _draw_wrapped_lines(
    layout: bpy.types.UILayout, text: str, max_chars: int
) -> None:
    words = text.split()
    if not words:
        return
    col = layout.column(align=True)
    line = words[0]
    for word in words[1:]:
        if len(line) + 1 + len(word) <= max_chars:
            line += " " + word
        else:
            col.label(text=line)
            line = word
    col.label(text=line)


class RBXRIGCHECK_PT_main(bpy.types.Panel):
    bl_label = "RbxRigCheck"
    bl_idname = "RBXRIGCHECK_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "RbxRigCheck"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        props = context.scene.rbx_rig_check
        wrap_chars = _calc_wrap_width(context)

        box = layout.box()
        box.prop(props, "target_armature")
        box.prop(props, "include_selected_meshes")

        row = box.row(align=True)
        row.scale_y = 1.25
        row.operator("rbx_rig_check.scan", icon="VIEWZOOM")
        if props.has_scanned:
            row.operator("rbx_rig_check.clear", text="", icon="X")

        if not props.has_scanned:
            layout.label(text="Select an Armature and click Scan Rig.", icon="INFO")
            return

        summary_box = layout.box()
        summary_box.label(text=f"Report: {props.scanned_armature_name}")
        counts = summary_box.row(align=True)
        counts.label(text=f"Err: {props.error_count}", icon="CANCEL")
        counts.label(text=f"Warn: {props.warning_count}", icon="ERROR")
        counts.label(text=f"Pass: {props.pass_count}", icon="CHECKMARK")
        summary_box.prop(props, "show_passing")

        for item in props.findings:
            if item.severity == "PASS" and not props.show_passing:
                continue

            card = layout.box()
            header = card.row(align=True)
            header.prop(
                item,
                "expanded",
                icon="TRIA_DOWN" if item.expanded else "TRIA_RIGHT",
                text="",
                emboss=False,
            )
            header.label(
                text=item.title,
                icon=_SEVERITY_ICONS.get(item.severity, "INFO"),
            )

            _draw_wrapped_lines(card, item.summary, wrap_chars)

            if item.expanded:
                details = card.column(align=True)
                details.label(text=f"Severity: {item.severity}")
                if item.object_name:
                    obj_row = details.row(align=True)
                    obj_row.label(text=f"Object: {item.object_name}")
                    op = obj_row.operator(
                        "rbx_rig_check.select_object",
                        text="Select",
                        icon="RESTRICT_SELECT_OFF",
                    )
                    op.object_name = item.object_name
                if item.bone_name:
                    details.label(text=f"Bone: {item.bone_name}")
                if item.vertex_preview:
                    _draw_wrapped_lines(
                        details, f"Vertices: {item.vertex_preview}", wrap_chars
                    )
                details.separator(factor=0.5)
                _draw_wrapped_lines(details, f"Why: {item.reason}", wrap_chars)
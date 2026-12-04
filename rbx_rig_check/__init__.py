import bpy

from .operators import (
    RBXRIGCHECK_OT_clear,
    RBXRIGCHECK_OT_scan,
    RBXRIGCHECK_OT_select_object,
)
from .properties import RBXRIGCHECK_FindingItem, RBXRIGCHECK_SceneProperties
from .ui import RBXRIGCHECK_PT_main

_CLASSES = (
    RBXRIGCHECK_FindingItem,
    RBXRIGCHECK_SceneProperties,
    RBXRIGCHECK_OT_scan,
    RBXRIGCHECK_OT_clear,
    RBXRIGCHECK_OT_select_object,
    RBXRIGCHECK_PT_main,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.rbx_rig_check = bpy.props.PointerProperty(
        type=RBXRIGCHECK_SceneProperties
    )


def unregister() -> None:
    if hasattr(bpy.types.Scene, "rbx_rig_check"):
        del bpy.types.Scene.rbx_rig_check
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
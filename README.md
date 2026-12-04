# RbxRigCheck

A lightweight, read-only Blender add-on that checks **custom skinned character rigs** for common Roblox compatibility problems before export.

## Supported Blender Version

- **Supported Series:** **Blender 5.2 LTS** (`5.2.0` baseline)
- **External Dependencies:** None (uses only Python standard library and Blender's built-in `bpy` / `mathutils` APIs)
- **Offline:** Requires no internet access or external services

> **Compatibility Policy:** `RbxRigCheck` targets the Blender 5.2 LTS branch for long-term stability. Other Blender versions have not been tested and are not officially supported.

## What It Checks

`RbxRigCheck` is built for **arbitrary custom skinned game rigs** (creatures, custom characters, NPCs, FPS viewmodels) and intentionally does **not** enforce R15 Marketplace naming or cage rules.

| Check | Severity | Details |
| :--- | :--- | :--- |
| **Max 4 bone influences per vertex** | `ERROR` / `WARNING` | Flags vertices with `> 4` active bone weights (`ERROR`), or `> 4` bone group slots including near-zero weights (`WARNING`). |
| **Unweighted / unnormalized vertices** | `ERROR` / `WARNING` | Flags vertices with no meaningful bone weight (`ERROR`) or weights not summing to `1.0` (`WARNING`). |
| **Root bone vertex weights** | `ERROR` | Flags any vertex weighted to a top-level root bone (or `Root` / `HumanoidRootNode`). |
| **Root bone positioning** | `ERROR` / `WARNING` | Flags root bone heads not positioned at `(0, 0, 0)` (`ERROR` in Armature space, `WARNING` if offset by Armature object transform), plus multiple top-level roots (`WARNING`). |
| **Object & Pose transforms** | `ERROR` / `WARNING` | Flags unapplied scale/rotation on the Armature or bound meshes (`ERROR`), non-zero object origins (`WARNING`), and residual Pose Mode transforms (`WARNING`). |
| **Armature modifiers** | `ERROR` / `WARNING` | Flags missing modifiers, empty/wrong Armature targets, disabled `Vertex Groups` (`ERROR`), plus `Bone Envelopes`, hidden viewport display, multiple Armature modifiers, or unapplied extra modifiers (`WARNING`). |
| **Mesh-to-Armature relationship** | `ERROR` / `WARNING` | Flags rigid bone-parented meshes, modifier-bound meshes not parented to the Armature, orphaned vertex groups (`WARNING`), and selected unlinked meshes with matching bone groups (`ERROR`). |

## Installation (Blender 5.2 LTS)

### Option A: Build and Install Extension Archive
1. Package the add-on folder into an extension `.zip` using Blender 5.2 LTS:
   ```bash
   blender --command extension build --source-dir rbx_rig_check --output-dir dist
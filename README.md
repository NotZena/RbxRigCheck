# RbxRigCheck

A lightweight, read-only Blender add-on that checks **custom skinned character rigs** for common Roblox compatibility problems before export.

## Supported Blender Version

- **Supported Series:** **Blender 5.2 LTS** (`5.2.0` baseline)
- **External Dependencies:** None (uses only Python standard library and Blender's built-in `bpy` / `mathutils` APIs)
- **Offline:** Requires no internet access or external services

> **Compatibility Policy:** `RbxRigCheck` targets the Blender 5.2 LTS branch for long-term stability. Other Blender versions have not been tested and are not officially supported.

## What It Checks

`RbxRigCheck` is built for **arbitrary custom skinned game rigs** (creatures, custom characters, NPCs, FPS viewmodels) and intentionally does **not** enforce R15 / Marketplace avatar rules.

It distinguishes between **mandatory Roblox specifications (`ERROR`)**, **broken Blender skinning exports (`ERROR`)**, and **best-practice checks (`WARNING`)**:

| Check | Severity | Details |
| :--- | :--- | :--- |
| **Max 4 bone influences per vertex** | `ERROR` / `WARNING` / `PASS` | Mandatory Roblox limit: flags vertices with `> 4` active bone weights (`ERROR`), `> 4` slots including near-zero weights (`WARNING`), or corrupted `NaN`/infinite weights (`ERROR`). |
| **Root bone vertex weights** | `ERROR` / `PASS` | Mandatory Roblox rule: flags vertices weighted to an unambiguous skeleton root bone (or top-level `Root`). Skips false errors on multi-root custom hierarchies and ignores unparented non-deform control/IK bones. |
| **Object & Pose transforms** | `ERROR` / `WARNING` / `PASS` | Mandatory Roblox rule: flags unapplied scale/rotation on the Armature or bound meshes (`ERROR`), non-zero object origins (`WARNING`), and residual Pose Mode transforms (`WARNING`). |
| **Root bone positioning** | `WARNING` / `PASS` | Best practice (Roblox *"should be 0, 0, 0"*): flags root bone heads not positioned at `(0, 0, 0)` in Armature or World space (`WARNING`), plus multiple top-level skeleton roots (`WARNING`). |
| **Unweighted / unnormalized vertices** | `WARNING` / `PASS` | Rigging best practice: flags vertices with no meaningful bone weight (`WARNING`), unnormalized weight sums (`WARNING`), or weights on non-deform bones (`WARNING`). |
| **Armature modifiers** | `ERROR` / `WARNING` / `PASS` | Blender export checks: flags missing modifiers on meshes with bone vertex groups, empty/wrong Armature targets, or disabled `Vertex Groups` (`ERROR`), plus `Bone Envelopes`, hidden viewport display, multiple Armature modifiers, or unapplied extra modifiers (`WARNING`). |
| **Mesh-to-Armature relationship** | `WARNING` / `PASS` | Pipeline checks: flags rigid bone-parented meshes, modifier-bound meshes not directly parented to the Armature, orphaned vertex groups, unlinked selected meshes, or armatures with no linked meshes (`WARNING`). |

## Installation (Blender 5.2 LTS)

### Option A: Download a Release
1. Download `rbx_rig_check-0.1.1.zip` from [Releases](https://github.com/NotZena/RbxRigCheck/releases).
2. In Blender 5.2 LTS, open **Edit > Preferences > Get Extensions**.
3. Open the top-right drop-down menu (`v`) and select **Install from Disk...**.
4. Choose the downloaded `.zip` file and enable **RbxRigCheck**.

### Option B: Build from Source
1. Package the add-on folder into an extension `.zip` using Blender 5.2 LTS:
   ```bash
   blender --command extension build --source-dir rbx_rig_check --output-dir dist
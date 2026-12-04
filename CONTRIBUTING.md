# Contributing to RbxRigCheck

Thanks for wanting to improve `RbxRigCheck`!

## Guiding Principles
- **Blender 5.2 LTS baseline:** Do not introduce APIs unavailable in Blender 5.2.0 LTS, and do not add external Python dependencies.
- **Read-only guarantee:** Checks must never mutate scene objects, meshes, weights, modifiers, or user selections.
- **No R15 assumptions:** Keep all checks applicable to arbitrary custom skinned rigs.

## Development Workflow
1. Fork and clone the repository.
2. Generate the example `.blend` fixtures locally:
   ```bash
   blender -b --factory-startup --python tests/build_fixtures.py
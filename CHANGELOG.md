# Changelog

## [0.1.1] - 2026-12-05
### Fixed
- Ignore unparented non-deform control/IK bones during root-bone detection.
- Avoid false `ERROR`s on custom rigs with multiple top-level skeleton roots.
- Guard selection discovery (`Include Selected Meshes`) against excluded ViewLayer collections (`RuntimeError`).
- Prevent cascading weight checks when a child mesh's Armature modifier targets a different armature.
- Guard weight scanner against non-finite (`NaN`/`inf`) vertex weights.
- Reclassify best-practice checks (`CHK_ROOT_POSITION`, `CHK_UNWEIGHTED_VERTS`, `CHK_REL_NO_MESHES`, `CHK_REL_UNLINKED_MATCHING_MESH`) from `ERROR` to `WARNING` per Roblox's General Specifications.
- Add explicit `Select` button (`rbx_rig_check.select_object`) inside expanded finding details without affecting `Scan Rig`'s read-only guarantee.
- Expand mutation and edge-case coverage in `tests/run_blender_tests.py`.

## [0.1.0] - 2026-12-05
- Initial release targeting Blender 5.2 LTS (`5.2.0` baseline).
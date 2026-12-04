# Changelog

## [0.1.0] - 2026-12-05
- Initial release targeting Blender 5.2 LTS (`5.2.0` baseline).
- Read-only N-panel inspector (`RbxRigCheck`) with `PASS`, `WARNING`, and `ERROR` findings.
- Checks for `>4` bone influences, unweighted/unnormalized vertices, root bone position & weights, object/pose transforms, Armature modifiers, and mesh-to-armature relationships.
- Added fixture generator (`tests/build_fixtures.py`) and headless test suite (`tests/run_blender_tests.py`).
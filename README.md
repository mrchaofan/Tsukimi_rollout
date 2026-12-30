# Tsukimi rollout

This repository archives the Blender project **回眸** and its LM modeling run. The character's head and body deliberately face opposite directions. The reference, model files, documentation, and recorded messages retain their original names and languages.

## Explore the project

- [Modeling notes](建模说明.md) and [reference](参考图.png)
- [Editable Blender scene](回眸.blend), [GLB export](回眸.glb), and [offline viewer](index.html)
- [Three views](三视图.png), [portrait](近景.png), [landmarks](锚点图.png), and [reference comparison](对比图.png)
- [Modeling workflow](.agents/skills/blender-portrait-fit/SKILL.md) and [working files](work/)
- [LM trajectory](LM/README.md), [event data](LM/trajectory.jsonl), and [project checksums](LM/project.sha256)

Open a local copy of `index.html` in a WebGL-capable browser to view the model. The archive preserves intermediate scenes, generated dependencies, and logs for provenance. Some scripts expect a macOS Blender installation, external assets, and the original directory layout.

## Archive scope

The snapshot contains 1,496 original project entries including two symbolic links. Only Finder metadata was left out. The LM directory and this README were added for the archive. Source files retain local project paths where present. Recorded shell commands describe the run and may change files if replayed.

The bundled packages retain their own licenses. The workflow uses Blender's [Human Base Meshes](https://download.blender.org/demo/asset-bundles/human-base-meshes/) as a starting point. The base asset license does not establish rights to the character design, reference artwork, or third-party dependencies.

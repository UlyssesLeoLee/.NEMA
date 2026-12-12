# Ariadne V884 — Ivory & Champagne-Gold Couture Style Transfer

**Status:** `STYLE_TRANSFER_CANDIDATE_NOT_FINAL`

V884 is a style-transfer derivative of the verified V882 GLB. The approved AI-generated character sheet `ariadne_s_regal_character_sheet.png` is the visual direction.

## Implemented
- Replaced the wine/red garment palette with pearl ivory bodice satin, warm ivory skirt satin and translucent ivory/champagne organza.
- Brightened champagne-gold hardware, embroidery, piping and gold thread materials.
- Shifted existing hair toward honey blonde and added blonde highlight / warm lowlight material assignments to selected curl groups.
- Reassigned the central laurel-crown gemstone to sapphire and shifted existing iris material factors toward warm hazel.
- Added a linked collarbone necklace with central and side sapphire stones.
- Added bilateral double gold upper-arm cuffs with sapphire bezels; these are parented to the existing left/right upper-arm bones.
- Parent-mounted necklace components to `spine01`.

## Preserved
- V882 body geometry, skinning and 98 morph targets.
- 219-joint skin rig.
- V881/V882 hidden subcutaneous inspection layers.
- Original 4K skin textures.
- Existing bodice, skirt, organza-wrap, crown, curl and gold-thread geometry.
- Existing gold-thread sphere and its rig relationship.

## Not claimed as complete
- Existing dress meshes were retained; this pass changes their PBR palette but does not yet perform a full couture pattern/cloth resculpt.
- The preview uses a bounded subset of the hair groom for rendering speed. The delivered GLB retains the complete groom.
- No new 20-second runway animation was added. V882 had zero animation clips; V884 also has zero clips.
- No Blender Cycles / Unreal final-quality render or 30-round 2D-to-3D geometry convergence was performed in this pass.

## Validation
The GLB container, chunk lengths, accessor references, material references, 219-joint skin, 98 morph targets, 8 new mesh/node objects, and accessory parent hierarchy were checked. The original V882 BIN chunk was compared byte-for-byte against the prefix of the V884 BIN chunk.

## Artifact
The GLB is 583,644,904 bytes and is delivered separately because it exceeds GitHub's standard 100 MB file limit.

- Output SHA-256: `b8f9e467a1ecf509dc4f58f4d0f052a8460607cc32b00af53dedd2240d80418d`
- Source SHA-256: `732cd8c9cc6eebc40b204619ec70fc695d0ec5d587c7412ee37a7f547d0e8ac7`

# Ariadne V881 — Subcutaneous Facial Anatomy

Status: **CANDIDATE_NOT_ART_APPROVED**

Source: `Ariadne_V879_R2_MouthMicrocontour_2D_CANDIDATE_NOT_FINAL.glb`  
Output: `Ariadne_V881_Subcutaneous_Facial_Anatomy_CANDIDATE_NOT_FINAL.glb`  
Output size: `516,829,728` bytes  
Output SHA-256: `2c3556e40002608467da42c15a59996b392bcc5881fffe4c1255cac0a25a92b4`

## Changes
- Added 22 reversible skin morph targets: 18 static and 4 expression correctives.
- Added the bilateral orbicularis oculi roll (卧蚕), lower/upper tarsal support, upper-lid fold, medial canthus transition, tear-trough softening, SOOF/malar blending, palpebromalar transition and lateral canthal support.
- Added a hidden-by-default subcutaneous cutaway layer: orbicularis oculi, upper/lower tarsal plates, levator palpebrae superioris, canthal tendons, lacrimal glands, infraorbital fat compartments, SOOF, malar fat pads, tear-trough ligaments and zygomaticus major/minor.
- Preserved the original skin topology, skin weights, 219-joint skin, 45 original morph targets and original GLB binary payload byte-for-byte.

## Validation
- GLB 2.0 chunk/accessor/bufferView checks: PASS.
- Original BIN payload preservation: PASS.
- Morph target count: 67 (45 original + 22 new).
- Hidden anatomy node attached to head joint: PASS.
- Independent trimesh scene reload: PASS (591 geometries).
- Animation clips: 0. The runway pose animation is **not** included or validated in V881.

The GLB exceeds GitHub's standard 100 MB per-file limit, so the binary is not committed here. The source, tests and diagnostics bundle is stored in Google Drive:
https://drive.google.com/drive/folders/12fFLjN9jLiiD1VJjMQl43wNavH2u3szc

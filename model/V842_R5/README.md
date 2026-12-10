# Ariadne V842 R5 recovery checkpoint

Static viewing derivative; not a final dance-ready release.

The immutable full native master is stored as four lossless ZIP slices in the owner's existing Google Drive model folder. The view GLB is stored as seven lossless ZIP slices. The exact names, archive hashes, member hashes and reconstructed output hashes are recorded in the accompanying Transfer Manifest. Google Drive permissions were not changed. Access to the owner's Drive is required; this Git checkout alone does not contain the large binary assets.

Download the listed slices into this directory and run `python Restore_Ariadne_V842_R5.py`. Extract `Ariadne_V842_R5_Master_Recovery.zip` after verification. It contains the complete V842 R5 original Blender master, execution scripts, shared helper kit, audit and comparison image. The scripts preserve their original runtime path assumptions; use Blender 4.5.3, Python/NumPy and the bundled helper kit and map paths to the local workspace. Reproduction from scratch on a fresh runner was not tested.

The viewing derivative retains all body surfaces, including garment-occluded limbs and the forehead/temples/side face/scalp. It uses spatially selected hair fibers and bounded strand sampling. Dynamic shared hair rigs and dance simulation are not yet implemented. Full native master must be used for future animation.

Validation: independent Trimesh 4.11.1 readback loaded 516 geometry primitives, 11,596,745 vertices and 22,942,900 triangles, with no required decoder extensions. This validates mesh reading, not the user's GPU viewer or animation behavior.

Drive recovery folder (owner access required): https://drive.google.com/drive/folders/1zbaCTS8bWfoo0JH0v6XE5QmVqPQ0XiPn

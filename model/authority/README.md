# V1040 repository authority migration

- Main previously carried five complete-authority snapshots V842-R5 through V850 and four regional YAML records V880–V884. V846–V850 contain face-first stage declarations; V880 contains a V879 source digest and topology-preservation optimization clause. They are retained byte-for-byte as historical evidence.
- V968's render-only workflow on its historical branch fixes the source to V967. Do not use it for current geometry work. The unrelated Maya converter is unchanged.
- The sole active master is the exact V1039 consolidated file, with integrated V1038 baseline and V1039 pose trial explicitly unaccepted.
- Policy CI verifies source identity declarations, historical blob hashes, duplicate/merge keys, independent scopes and release status. The old anchor suite runs independently as a fixture.
- Repository policy checks do not prove evaluated geometry, rendering, collision, full-body IK or artistic acceptance. The external V1039 geometry controller still needs portable integration. No new model or render was produced by this repository migration.

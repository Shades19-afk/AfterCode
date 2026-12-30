# Local release gates

- [x] Preserve frozen evidence. Use a separate preview branch and clean database.
- [x] Build static export, run regression, integrity, lint, type, browser and accessibility checks.
- [x] Capture real screenshots and the 76-second fixture demonstration.
- [ ] Reconcile the owner's later milestones and repeat the suite against that exact tree.
- [ ] Validate the Windows launcher, native editor host, supported browsers and real provider/vault configurations on target systems.
- [ ] Complete independent accessibility and authorized real-world testing.
- [ ] Complete security, privacy, dependency, license and package identity review. Obtain owner approval before any publication.

## Packaging

From an activated developer environment run the dashboard build in CONTRIBUTING.md. Run `python scripts/package.py ../artifacts`. From distribution/editor run `vsce package --no-dependencies --allow-missing-repository --skip-license -o ../../../artifacts/aftercode-local-0.12.0.vsix` for the private preview. Inspect archive manifests and checksums. Validate installation in an empty tools folder. Keep launch/ separate from the dashboard. No packaging command publishes a release.

## Rollback drill

Stop active runs and shut down the server. Save the data directory, media and any configured overrides privately. Follow [removal instructions](INSTALLATION.md). Start the prior release on a different port with a copy of its own backup. Check project registration, run history and local-only settings before resuming. Retain newer copies until recovery is confirmed.

# Stocked native application work

Preserve the existing bundle identifiers, URL schemes, storage formats and user data. The Xcode project and schemes remain named Pantry. The application display name is Stocked.

For application changes, finish with configuration validation, relevant core tests, a signed device build, and deployment using `python3 ci/deploy-iphone.py --since <revision-before-your-changes>`. The script prefers an available wireless connection to the owner's iPhone 16 Plus and falls back to its USB connection. It uses the existing Apple Developer team or an explicit `--team` value. Keep team/account settings local and never commit credentials, signing profiles, private keys or Firebase registrations.

Report deployment as pending if the iPhone is unavailable, locked or needs owner interaction. Never deploy a failed build. Documentation-only changes require no device deployment. Install updates in place, preserving the data container. Never uninstall, erase devices or modify production services as part of deployment.

Preserve the approved original refrigerator PNG in `native/Branding/Originals` and the exact bundled opening MP4. Keep the opaque 1024-square AppIcon on the main application target. Opening playback occurs once per process launch and must gracefully yield to the existing interface on failure.

Before completion, report validation, signing, install, launch and any pending physical acceptance checks. Commit and push only when the user has authorized it.

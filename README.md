# Personal VoiceInk source build

Builds official VoiceInk 2.30 for Apple Silicon with the upstream `LOCAL_BUILD`
configuration. It requires no paid license. Xcode runs on a standard GitHub macOS
runner; it does not need to be installed on the destination Mac.

- App source: Beingpax/VoiceInk, commit `baf4556c6d62d70d2f85d4526f39bca26d362c0f` (v2.30).
- Whisper dependency: ggml-org/whisper.cpp, commit `96ec4d9823e9d0211944172da35f9f29134af990` (v1.9.6).
- Swift package versions come from the app's committed Package.resolved.
- The app source is unchanged. The Whisper build selects macOS/arm64 from its upstream build script.
- The workflow is manually triggered, has no schedule, and stores its output in a draft release.
- The repository contains the build recipe only. No local settings, recordings, models, or credentials are uploaded.
- The app is ad-hoc signed; automatic app updates and iCloud dictionary sync are unavailable in local builds.

Standard GitHub-hosted runners are free for public repositories. Draft release
assets are used instead of billable Actions artifact or cache storage.

VoiceInk is GPL-3.0. Its source and license are included in the source archive.
Upstream: https://github.com/Beingpax/VoiceInk

The [first build](https://github.com/cusalik/voiceink-local-build/actions/runs/49058430097)
completed successfully. It verified the app's ad-hoc signature, arm64 architecture,
version, and unchanged package lockfile. The draft release
`voiceink-2.30-49058430097` contains the app ZIP, its SHA-256 checksum, the upstream
source archive, and a build receipt with the source revisions and binary hash.

#!/usr/bin/env python3
"""Build upstream VoiceInk with its documented LOCAL_BUILD flag on a hosted Mac."""
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess

APP_REV = "baf4556c6d62d70d2f85d4526f39bca26d362c0f"
WHISPER_REV = "96ec4d9823e9d0211944172da35f9f29134af990"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"


def run(args, cwd=None, capture=False):
    result = subprocess.run(args, cwd=cwd, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def clone(url, rev, destination):
    if destination.exists():
        raise RuntimeError(f"Build directory already exists: {destination}")
    run(["git", "init", str(destination)])
    run(["git", "remote", "add", "origin", url], cwd=destination)
    run(["git", "fetch", "--depth", "1", "origin", rev], cwd=destination)
    run(["git", "checkout", "--detach", "FETCH_HEAD"], cwd=destination)
    assert run(["git", "rev-parse", "HEAD"], cwd=destination, capture=True) == rev


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def make_macos_whisper_script(original):
    # Reuse upstream's build and packaging functions, selecting only macOS/arm64.
    prefix = original.split('echo "Building for iOS simulator..."', 1)[0]
    macos = original.split('echo "Building for macOS..."', 1)[1].split(
        'echo "Building for visionOS..."', 1)[0]
    if len(prefix) < 5000 or "cmake --build build-macos" not in macos:
        raise RuntimeError("Unexpected upstream whisper build script")
    prefix = prefix.replace('archs="arm64 x86_64"', 'archs="arm64"')
    macos = macos.replace('CMAKE_OSX_ARCHITECTURES="arm64;x86_64"',
                          'CMAKE_OSX_ARCHITECTURES="arm64"')
    suffix = r'''
setup_framework_structure "build-macos" ${MACOS_MIN_OS_VERSION} "macos"
combine_static_libraries "build-macos" "Release" "macos" "false"
xcodebuild -create-xcframework \
    -framework "$(pwd)/build-macos/framework/whisper.framework" \
    -debug-symbols "$(pwd)/build-macos/dSYMs/whisper.dSYM" \
    -output "$(pwd)/build-apple/whisper.xcframework"
'''
    return prefix + '\necho "Building for macOS arm64..."\n' + macos + suffix


def main():
    OUT.mkdir(exist_ok=True)
    temporary = Path(os.environ.get("RUNNER_TEMP", str(ROOT / ".build-work")))
    temporary.mkdir(exist_ok=True)
    source = temporary / "voiceink-source"
    whisper = Path.home() / "VoiceInk-Dependencies/whisper.cpp"
    whisper.parent.mkdir(exist_ok=True)
    clone("https://github.com/Beingpax/VoiceInk.git", APP_REV, source)
    clone("https://github.com/ggml-org/whisper.cpp.git", WHISPER_REV, whisper)
    script = temporary / "build-whisper-macos.sh"
    script.write_text(make_macos_whisper_script((whisper / "build-xcframework.sh").read_text()))
    run(["bash", "-n", str(script)])
    run(["bash", str(script)], cwd=whisper)

    resolved = source / "VoiceInk.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved"
    resolved_hash = sha256(resolved)
    derived = source / ".local-build"
    # These are the upstream make-local settings, plus an arm64 destination and locked packages.
    run(["xcodebuild", "-project", "VoiceInk.xcodeproj", "-scheme", "VoiceInk",
         "-configuration", "Release", "-derivedDataPath", str(derived),
         "-destination", "generic/platform=macOS", "-xcconfig", "LocalBuild.xcconfig",
         "CODE_SIGN_IDENTITY=-", "CODE_SIGNING_REQUIRED=NO", "CODE_SIGNING_ALLOWED=YES",
         "DEVELOPMENT_TEAM=", "CODE_SIGN_ENTITLEMENTS=" + str(source / "VoiceInk/VoiceInk.local.entitlements"),
         "SWIFT_ACTIVE_COMPILATION_CONDITIONS=$(inherited) LOCAL_BUILD",
         "ARCHS=arm64", "ONLY_ACTIVE_ARCH=YES", "-onlyUsePackageVersionsFromResolvedFile",
         "-skipPackagePluginValidation", "-skipMacroValidation", "build"], cwd=source)
    if sha256(resolved) != resolved_hash:
        raise RuntimeError("Package resolution changed during the build")
    app = derived / "Build/Products/Release/VoiceInk.app"
    run(["codesign", "--verify", "--deep", "--strict", str(app)])
    binary = app / "Contents/MacOS/VoiceInk"
    assert run(["lipo", "-archs", str(binary)], capture=True) == "arm64"
    with (app / "Contents/Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    assert info["CFBundleShortVersionString"] == "2.30", info["CFBundleShortVersionString"]
    app_zip = OUT / "VoiceInk-2.30-arm64.zip"
    run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app), str(app_zip)])
    digest = sha256(app_zip)
    (OUT / (app_zip.name + ".sha256")).write_text(f"{digest}  {app_zip.name}\n")
    run(["git", "archive", "--format=tar.gz", "--prefix=VoiceInk-2.30/",
         "--output=" + str(OUT / "VoiceInk-2.30-source.tar.gz"), APP_REV], cwd=source)
    receipt = {"voiceink_revision": APP_REV, "whisper_revision": WHISPER_REV,
               "package_resolved_sha256": resolved_hash, "local_build": True,
               "architecture": "arm64", "signing": "ad-hoc",
               "xcode": run(["xcodebuild", "-version"], capture=True),
               "bundle_identifier": info["CFBundleIdentifier"],
               "app_binary_sha256": sha256(binary), "zip_sha256": digest}
    (OUT / "build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()

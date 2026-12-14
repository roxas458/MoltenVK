#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Invoke with bash Scripts/build_ios_experimental.sh [device|simulator|both].
set -euo pipefail

target="${1:-device}"
case "$target" in
    device|simulator|both) ;;
    *) echo "Usage: $0 [device|simulator|both]" >&2; exit 2 ;;
esac
if [[ "$(uname -s)" != Darwin ]]; then
    echo "This build requires macOS and Xcode." >&2
    exit 1
fi
for tool in xcodebuild cmake ninja git make; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
cd "$(dirname "${BASH_SOURCE[0]}")/.."
xcodebuild -version
git rev-parse HEAD
case "$target" in
    device)
        xcrun --sdk iphoneos --show-sdk-path
        ./fetchDependencies --ios
        make ios
        ;;
    simulator)
        xcrun --sdk iphonesimulator --show-sdk-path
        ./fetchDependencies --iossim
        make iossim
        ;;
    both)
        xcrun --sdk iphoneos --show-sdk-path
        xcrun --sdk iphonesimulator --show-sdk-path
        ./fetchDependencies --ios --iossim
        make ios
        make iossim
        ;;
esac
echo "Build commands completed. Inspect the Package directory and validate on device."

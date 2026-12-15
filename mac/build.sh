#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
app=build/BassLab.app/Contents
mkdir -p "$app/MacOS"
/usr/bin/xcrun swiftc -parse-as-library -O -target "$(uname -m)-apple-macos13.0" mac/BassLab.swift -o "$app/MacOS/BassLab"
cp mac/Info.plist "$app/"
codesign --force --sign - build/BassLab.app

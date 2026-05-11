#!/usr/bin/env bash
# Download a static, libass-enabled ffmpeg + ffprobe into ./.bin/
# Supported: macOS (Intel + Apple Silicon via Homebrew), Linux (x86_64, arm64).
set -euo pipefail

DEST=".bin"
mkdir -p "$DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

OS="$(uname -s)"
ARCH="$(uname -m)"

echo "Detected: $OS / $ARCH"

install_via_brew() {
  if ! command -v brew >/dev/null 2>&1; then
    echo "Homebrew not found. Install it from https://brew.sh and re-run." >&2
    return 1
  fi
  brew list ffmpeg >/dev/null 2>&1 || brew install ffmpeg
  ln -sf "$(brew --prefix)/bin/ffmpeg"  "$DEST/ffmpeg"
  ln -sf "$(brew --prefix)/bin/ffprobe" "$DEST/ffprobe"
}

case "$OS" in
  Darwin)
    if [ "$ARCH" = "x86_64" ]; then
      echo "Downloading evermeet static builds (macOS Intel)..."
      curl -fSL https://evermeet.cx/ffmpeg/getrelease/zip         -o "$TMP/ffmpeg.zip"
      curl -fSL https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip -o "$TMP/ffprobe.zip"
      unzip -o "$TMP/ffmpeg.zip"  -d "$DEST" >/dev/null
      unzip -o "$TMP/ffprobe.zip" -d "$DEST" >/dev/null
      chmod +x "$DEST/ffmpeg" "$DEST/ffprobe"
    else
      echo "Apple Silicon: installing via Homebrew (no maintained static build for arm64)..."
      install_via_brew
    fi
    ;;
  Linux)
    case "$ARCH" in
      x86_64|amd64)   SUFFIX="amd64" ;;
      aarch64|arm64)  SUFFIX="arm64" ;;
      *) echo "Unsupported Linux arch: $ARCH" >&2; exit 1 ;;
    esac
    URL="https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-${SUFFIX}-static.tar.xz"
    echo "Downloading $URL ..."
    curl -fSL "$URL" -o "$TMP/ffmpeg.tar.xz"
    tar -xJf "$TMP/ffmpeg.tar.xz" -C "$TMP"
    DIR="$(find "$TMP" -maxdepth 1 -type d -name 'ffmpeg-*-static' | head -1)"
    cp "$DIR/ffmpeg"  "$DEST/ffmpeg"
    cp "$DIR/ffprobe" "$DEST/ffprobe"
    chmod +x "$DEST/ffmpeg" "$DEST/ffprobe"
    ;;
  *)
    echo "Unsupported OS: $OS. Please install ffmpeg manually and ensure it is on PATH." >&2
    exit 1
    ;;
esac

echo
"$DEST/ffmpeg" -version | head -1
echo "✅ ffmpeg + ffprobe ready in $DEST/"

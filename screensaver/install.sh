#!/bin/bash
# Install script for Paradise City Mission Control Screen Saver

set -e

echo "🚀 Installing Paradise City Mission Control Screen Saver..."

BUNDLE_NAME="ParadiseCity.saver"
BUILD_DIR="build"
INSTALL_DIR="$HOME/Library/Screen Savers"

# Check if built
if [ ! -d "$BUILD_DIR/$BUNDLE_NAME" ]; then
    echo "❌ Screen saver not built yet!"
    echo "Run ./build.sh first"
    exit 1
fi

# Create install directory if needed
mkdir -p "$INSTALL_DIR"

# Remove old version if exists
if [ -d "$INSTALL_DIR/$BUNDLE_NAME" ]; then
    echo "🗑️  Removing old version..."
    rm -rf "$INSTALL_DIR/$BUNDLE_NAME"
fi

# Copy new version
echo "📦 Installing screen saver..."
cp -R "$BUILD_DIR/$BUNDLE_NAME" "$INSTALL_DIR/"

# Sign it
codesign --force --deep --sign - "$INSTALL_DIR/$BUNDLE_NAME"

echo ""
echo "✅ Installation complete!"
echo ""
echo "🖥️  The screen saver has been installed to:"
echo "   $INSTALL_DIR/$BUNDLE_NAME"
echo ""
echo "To activate:"
echo "  1. Open System Settings → Lock Screen"
echo "  2. Select 'Paradise City Mission Control' from the screen saver dropdown"
echo ""
echo "To preview:"
echo "  1. Open System Settings → Lock Screen"
echo "  2. Click on 'Paradise City Mission Control' and select Preview"
echo ""
echo "⚙️  To configure, click 'Options...' in the screen saver settings"

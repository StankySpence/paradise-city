#!/bin/bash
# Build script for Paradise City Mission Control Screen Saver

set -e

echo "🏗️  Building Paradise City Mission Control Screen Saver..."

# Configuration
PROJECT_NAME="ParadiseCityScreenSaver"
BUNDLE_NAME="ParadiseCity.saver"
BUILD_DIR="build"
INSTALL_DIR="$HOME/Library/Screen Savers"

# Clean previous build
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"

echo "📦 Creating screen saver bundle structure..."

# Create bundle structure
BUNDLE_DIR="$BUILD_DIR/$BUNDLE_NAME"
mkdir -p "$BUNDLE_DIR/Contents/MacOS"
mkdir -p "$BUNDLE_DIR/Contents/Resources"

echo "⚙️  Compiling Swift source files..."

# Find all Swift files
SWIFT_FILES=$(find ParadiseCityScreenSaver -name "*.swift")

# Compile using Swift compiler
# Note: This requires Xcode Command Line Tools
swiftc \
    -target arm64-apple-macos12 \
    -sdk $(xcrun --sdk macosx --show-sdk-path) \
    -F /System/Library/Frameworks \
    -F /System/Library/PrivateFrameworks \
    -framework ScreenSaver \
    -framework SwiftUI \
    -framework Combine \
    -framework Foundation \
    -emit-library \
    -o "$BUNDLE_DIR/Contents/MacOS/$PROJECT_NAME" \
    $SWIFT_FILES

echo "📝 Copying resources..."

# Copy Info.plist
cp ParadiseCityScreenSaver/Info.plist "$BUNDLE_DIR/Contents/"

echo "🔏 Signing bundle..."

# Ad-hoc sign the bundle
codesign --force --deep --sign - "$BUNDLE_DIR"

echo "📋 Bundle created at: $BUNDLE_DIR"

echo ""
echo "✅ Build complete!"
echo ""
echo "To install the screen saver, run:"
echo "  ./install.sh"
echo ""
echo "Or manually copy $BUNDLE_NAME to:"
echo "  ~/Library/Screen Savers/"

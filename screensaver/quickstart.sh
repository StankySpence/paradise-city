#!/bin/bash
# Quick Start Script for Paradise City Screen Saver

echo "🌆 Paradise City Mission Control Screen Saver"
echo "═══════════════════════════════════════════"
echo ""

# Check macOS version
echo "📋 Checking system requirements..."
OS_VERSION=$(sw_vers -productVersion)
echo "   macOS version: $OS_VERSION"

# Check Xcode
if ! command -v xcodebuild &> /dev/null; then
    echo "❌ Xcode not found!"
    echo "   Please install Xcode from the App Store"
    exit 1
fi
echo "   Xcode: $(xcodebuild -version | head -1)"

# Check Swift
if ! command -v swift &> /dev/null; then
    echo "❌ Swift not found!"
    exit 1
fi
echo "   Swift: $(swift --version | head -1)"
echo ""

# Show options
echo "🔧 Build Options:"
echo ""
echo "   1) Build with Makefile (Recommended)"
echo "      Run: make install"
echo ""
echo "   2) Build with Xcode"
echo "      Open: ParadiseCityScreenSaver.xcodeproj"
echo "      Press ⌘+B to build"
echo ""
echo "   3) Build with Scripts"
echo "      Run: ./build.sh && ./install.sh"
echo ""
echo "📖 Documentation:"
echo "   • README.md - Full documentation"
echo "   • build.sh - Build script"
echo "   • install.sh - Install script"
echo ""
echo "⚡ Quick Commands:"
echo "   make build      - Build only"
echo "   make install    - Build and install"
echo "   make clean      - Clean build files"
echo "   make uninstall  - Remove from system"
echo ""

# Ask if user wants to build now
read -p "🚀 Build and install now? (y/n) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    make install
else
    echo ""
    echo "You can build anytime by running: make install"
fi

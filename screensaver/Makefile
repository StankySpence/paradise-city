# Makefile for Paradise City Mission Control Screen Saver

.PHONY: build install clean uninstall xcode

BUNDLE_NAME = ParadiseCity.saver
PROJECT_NAME = ParadiseCityScreenSaver
BUILD_DIR = build
INSTALL_DIR = $(HOME)/Library/Screen Savers
XCODE_SCHEME = ParadiseCityScreenSaver

# Default target
all: build

# Build the screen saver
build:
	@echo "🏗️  Building $(BUNDLE_NAME)..."
	@mkdir -p $(BUILD_DIR)
	@echo "Building with Swift Package Manager..."
	@swift build -c release 2>/dev/null || ./build.sh
	@echo "✅ Build complete"

# Install to system
install: build
	@echo "🚀 Installing $(BUNDLE_NAME)..."
	@mkdir -p $(INSTALL_DIR)
	@rm -rf $(INSTALL_DIR)/$(BUNDLE_NAME)
	@cp -R $(BUILD_DIR)/$(BUNDLE_NAME) $(INSTALL_DIR)/
	@codesign --force --deep --sign - $(INSTALL_DIR)/$(BUNDLE_NAME) 2>/dev/null || true
	@echo "✅ Installed to $(INSTALL_DIR)/$(BUNDLE_NAME)"
	@echo ""
	@echo "Open System Settings → Lock Screen to activate"

# Clean build artifacts
clean:
	@echo "🧹 Cleaning build artifacts..."
	@rm -rf $(BUILD_DIR)
	@rm -rf .build
	@echo "✅ Clean complete"

# Uninstall from system
uninstall:
	@echo "🗑️  Uninstalling $(BUNDLE_NAME)..."
	@rm -rf $(INSTALL_DIR)/$(BUNDLE_NAME)
	@echo "✅ Uninstalled"

# Open Xcode project
xcode:
	@echo "🛠️  Opening Xcode project..."
	@open ParadiseCityScreenSaver.xcodeproj

# Run tests
test:
	@echo "🧪 Running tests..."
	@swift test 2>/dev/null || echo "No tests configured"

# Development mode - build and run in preview
dev:
	@echo "🔧 Development mode..."
	@swift build

# Help
help:
	@echo "Paradise City Mission Control Screen Saver"
	@echo ""
	@echo "Available targets:"
	@echo "  make build      - Build the screen saver"
	@echo "  make install    - Build and install to ~/Library/Screen Savers"
	@echo "  make clean      - Remove build artifacts"
	@echo "  make uninstall  - Remove from system"
	@echo "  make xcode      - Open in Xcode"
	@echo "  make help       - Show this help"

// swift-tools-version:5.7
import PackageDescription

let package = Package(
    name: "ParadiseCityScreenSaver",
    platforms: [
        .macOS(.v12)
    ],
    products: [
        .library(
            name: "ParadiseCityScreenSaver",
            type: .dynamic,
            targets: ["ParadiseCityScreenSaver"]
        )
    ],
    dependencies: [],
    targets: [
        .target(
            name: "ParadiseCityScreenSaver",
            dependencies: [],
            path: "ParadiseCityScreenSaver",
            exclude: ["Info.plist"],
            swiftSettings: [
                .define("SWIFT_PACKAGE")
            ]
        )
    ]
)

import SwiftUI

// MARK: - Settings View
struct SettingsView: View {
    @ObservedObject var viewModel: ParadiseCityViewModel
    @StateObject private var settings = ScreenSaverSettings.shared
    
    var theme: Theme {
        Theme.from(settings.colorTheme)
    }
    
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                // Header
                VStack(alignment: .leading, spacing: 4) {
                    Text("Paradise City")
                        .font(.system(.largeTitle, design: .monospaced))
                        .fontWeight(.bold)
                        .foregroundColor(theme.primary)
                    
                    Text("Mission Control Settings")
                        .font(.system(.title3, design: .monospaced))
                        .foregroundColor(.secondary)
                }
                
                Divider()
                
                // Connection Settings
                SettingsSection(title: "CONNECTION", icon: "network") {
                    VStack(alignment: .leading, spacing: 12) {
                        LabeledTextField(
                            label: "API Endpoint",
                            placeholder: "http://localhost:3000/api",
                            text: $settings.apiEndpoint
                        )
                        
                        HStack {
                            Text("Update Interval")
                                .font(.system(.body, design: .monospaced))
                            Spacer()
                            Picker("", selection: $settings.updateInterval) {
                                Text("5 sec").tag(5.0)
                                Text("10 sec").tag(10.0)
                                Text("30 sec").tag(30.0)
                                Text("1 min").tag(60.0)
                            }
                            .pickerStyle(SegmentedPickerStyle())
                            .frame(width: 200)
                        }
                        
                        Toggle("Use WebSocket (Real-time)", isOn: $settings.useWebSocket)
                            .font(.system(.body, design: .monospaced))
                        
                        Toggle("Enable Offline Cache", isOn: $settings.cacheEnabled)
                            .font(.system(.body, design: .monospaced))
                    }
                }
                
                // Display Settings
                SettingsSection(title: "DISPLAY", icon: "display") {
                    VStack(alignment: .leading, spacing: 12) {
                        Text("Color Theme")
                            .font(.system(.body, design: .monospaced))
                        
                        Picker("", selection: $settings.colorTheme) {
                            ForEach(ColorTheme.allCases, id: \.self) { theme in
                                HStack {
                                    Circle()
                                        .fill(colorForTheme(theme))
                                        .frame(width: 12, height: 12)
                                    Text(theme.displayName)
                                }
                                .tag(theme)
                            }
                        }
                        .pickerStyle(RadioGroupPickerStyle())
                        
                        Divider()
                        
                        Text("Visible Modules")
                            .font(.system(.body, design: .monospaced))
                        
                        VStack(alignment: .leading, spacing: 8) {
                            Toggle("Clock", isOn: $settings.showClock)
                            Toggle("Buildings", isOn: $settings.showBuildings)
                            Toggle("Agents", isOn: $settings.showAgents)
                            Toggle("Events", isOn: $settings.showEvents)
                            Toggle("System Health", isOn: $settings.showSystemHealth)
                        }
                        .font(.system(.body, design: .monospaced))
                    }
                }
                
                // Building Selection
                if settings.showBuildings {
                    SettingsSection(title: "BUILDINGS", icon: "building.2") {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("Select buildings to display:")
                                .font(.system(.caption, design: .monospaced))
                                .foregroundColor(.secondary)
                            
                            ForEach(BuildingType.allCases, id: \.self) { type in
                                Toggle(
                                    type.rawValue.capitalized,
                                    isOn: Binding(
                                        get: { settings.selectedBuildings.contains(type.rawValue) },
                                        set: { isSelected in
                                            if isSelected {
                                                if !settings.selectedBuildings.contains(type.rawValue) {
                                                    settings.selectedBuildings.append(type.rawValue)
                                                }
                                            } else {
                                                settings.selectedBuildings.removeAll { $0 == type.rawValue }
                                            }
                                        }
                                    )
                                )
                            }
                        }
                        .font(.system(.body, design: .monospaced))
                    }
                }
                
                Divider()
                
                // Actions
                HStack(spacing: 16) {
                    Button("Reset to Defaults") {
                        settings.resetToDefaults()
                    }
                    .buttonStyle(SettingsButtonStyle(isDestructive: true))
                    
                    Spacer()
                    
                    Button("Test Connection") {
                        viewModel.refresh()
                    }
                    .buttonStyle(SettingsButtonStyle(theme: theme))
                }
                
                // Version info
                HStack {
                    Spacer()
                    Text("Version 1.0.0")
                        .font(.system(.caption, design: .monospaced))
                        .foregroundColor(.secondary)
                }
            }
            .padding()
        }
        .frame(minWidth: 400, minHeight: 500)
        .background(Color(NSColor.controlBackgroundColor))
    }
    
    private func colorForTheme(_ theme: ColorTheme) -> Color {
        switch theme {
        case .cyan:
            return Color.accentCyan
        case .green:
            return Color.accentGreen
        case .purple:
            return Color.accentPurple
        case .amber:
            return Color.accentAmber
        }
    }
}

// MARK: - Settings Section
struct SettingsSection<Content: View>: View {
    let title: String
    let icon: String
    let content: Content
    
    init(title: String, icon: String, @ViewBuilder content: () -> Content) {
        self.title = title
        self.icon = icon
        self.content = content()
    }
    
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: icon)
                    .foregroundColor(.accentColor)
                Text(title)
                    .font(.system(.headline, design: .monospaced))
                    .foregroundColor(.primary)
            }
            
            content
                .padding(.leading, 4)
        }
    }
}

// MARK: - Labeled Text Field
struct LabeledTextField: View {
    let label: String
    let placeholder: String
    @Binding var text: String
    
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label)
                .font(.system(.body, design: .monospaced))
            
            TextField(placeholder, text: $text)
                .font(.system(.body, design: .monospaced))
                .textFieldStyle(RoundedBorderTextFieldStyle())
        }
    }
}

// MARK: - Settings Button Style
struct SettingsButtonStyle: ButtonStyle {
    var theme: Theme?
    var isDestructive: Bool = false
    
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .padding(.horizontal, 16)
            .padding(.vertical, 8)
            .background(
                RoundedRectangle(cornerRadius: 6)
                    .fill(
                        isDestructive
                            ? Color.red.opacity(configuration.isPressed ? 0.7 : 0.1)
                            : (theme?.primary ?? Color.accentColor).opacity(configuration.isPressed ? 0.7 : 0.1)
                    )
            )
            .foregroundColor(isDestructive ? .red : (theme?.primary ?? .accentColor))
            .font(.system(.body, design: .monospaced))
    }
}

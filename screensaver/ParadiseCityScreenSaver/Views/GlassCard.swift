import SwiftUI

// MARK: - Glass Card Component
struct GlassCard<Content: View>: View {
    let theme: Theme
    let content: Content
    
    init(theme: Theme, @ViewBuilder content: () -> Content) {
        self.theme = theme
        self.content = content()
    }
    
    var body: some View {
        content
            .background(
                ZStack {
                    // Frosted glass background
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color.cardBackground.opacity(0.7))
                    
                    // Subtle gradient overlay
                    RoundedRectangle(cornerRadius: 12)
                        .fill(
                            LinearGradient(
                                gradient: Gradient(colors: [
                                    theme.primary.opacity(0.03),
                                    Color.clear,
                                    theme.primary.opacity(0.02)
                                ]),
                                startPoint: .topLeading,
                                endPoint: .bottomTrailing
                            )
                        )
                    
                    // Border
                    RoundedRectangle(cornerRadius: 12)
                        .stroke(
                            LinearGradient(
                                gradient: Gradient(colors: [
                                    theme.primary.opacity(0.3),
                                    theme.primary.opacity(0.1),
                                    theme.primary.opacity(0.2)
                                ]),
                                startPoint: .topLeading,
                                endPoint: .bottomTrailing
                            ),
                            lineWidth: 1
                        )
                }
            )
            .shadow(color: Color.black.opacity(0.3), radius: 10, x: 0, y: 4)
    }
}

// MARK: - Glow Effect Modifier
struct GlowEffect: ViewModifier {
    let color: Color
    let radius: CGFloat
    
    func body(content: Content) -> some View {
        content
            .shadow(color: color.opacity(0.5), radius: radius / 2, x: 0, y: 0)
            .shadow(color: color.opacity(0.3), radius: radius, x: 0, y: 0)
    }
}

extension View {
    func glow(color: Color, radius: CGFloat = 10) -> some View {
        modifier(GlowEffect(color: color, radius: radius))
    }
}

// MARK: - Animated Border
struct AnimatedBorder: ViewModifier {
    let theme: Theme
    @State private var isAnimating = false
    
    func body(content: Content) -> some View {
        content
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(
                        AngularGradient(
                            gradient: Gradient(colors: [
                                theme.primary.opacity(0),
                                theme.primary,
                                theme.primary.opacity(0)
                            ]),
                            center: .center,
                            angle: .degrees(isAnimating ? 360 : 0)
                        ),
                        lineWidth: 1
                    )
            )
            .onAppear {
                withAnimation(
                    Animation.linear(duration: 3)
                        .repeatForever(autoreverses: false)
                ) {
                    isAnimating = true
                }
            }
    }
}

extension View {
    func animatedBorder(theme: Theme) -> some View {
        modifier(AnimatedBorder(theme: theme))
    }
}

// MARK: - Scan Line Effect
struct ScanLineEffect: View {
    let theme: Theme
    @State private var offset: CGFloat = -100
    
    var body: some View {
        GeometryReader { geometry in
            Rectangle()
                .fill(
                    LinearGradient(
                        gradient: Gradient(colors: [
                            Color.clear,
                            theme.primary.opacity(0.2),
                            Color.clear
                        ]),
                        startPoint: .top,
                        endPoint: .bottom
                    )
                )
                .frame(height: 2)
                .offset(y: offset)
                .onAppear {
                    withAnimation(
                        Animation.linear(duration: 4)
                            .repeatForever(autoreverses: false)
                    ) {
                        offset = geometry.size.height + 100
                    }
                }
        }
    }
}

// MARK: - Data Flow Animation
struct DataFlowIndicator: View {
    let theme: Theme
    @State private var phase: CGFloat = 0
    
    var body: some View {
        HStack(spacing: 4) {
            ForEach(0..<3) { index in
                Circle()
                    .fill(theme.primary)
                    .frame(width: 4, height: 4)
                    .opacity(phase > CGFloat(index) * 0.3 ? 1 : 0.3)
            }
        }
        .onAppear {
            withAnimation(
                Animation.easeInOut(duration: 0.6)
                    .repeatForever(autoreverses: true)
            ) {
                phase = 1
            }
        }
    }
}

// MARK: - Pulsing Dot
struct PulsingDot: View {
    let color: Color
    @State private var isPulsing = false
    
    var body: some View {
        ZStack {
            Circle()
                .fill(color)
                .frame(width: 8, height: 8)
            
            Circle()
                .fill(color)
                .frame(width: 16, height: 16)
                .opacity(isPulsing ? 0 : 0.5)
                .scaleEffect(isPulsing ? 1.5 : 0.5)
        }
        .onAppear {
            withAnimation(
                Animation.easeOut(duration: 1)
                    .repeatForever(autoreverses: false)
            ) {
                isPulsing = true
            }
        }
    }
}

// MARK: - Terminal Text Effect
struct TerminalText: View {
    let text: String
    let theme: Theme
    @State private var displayedText = ""
    
    var body: some View {
        Text(displayedText)
            .font(.system(.body, design: .monospaced))
            .foregroundColor(theme.primary)
            .onAppear {
                typeText()
            }
            .onChange(of: text) { _ in
                displayedText = ""
                typeText()
            }
    }
    
    private func typeText() {
        var index = text.startIndex
        Timer.scheduledTimer(withTimeInterval: 0.03, repeats: true) { timer in
            if index < text.endIndex {
                displayedText.append(text[index])
                index = text.index(after: index)
            } else {
                timer.invalidate()
            }
        }
    }
}

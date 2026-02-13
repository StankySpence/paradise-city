# Abledumb Reboot Plan

**Date:** 2026-02-05
**Status:** READY FOR EXECUTION
**Execution Model:** Sonnet swarms (parallel agents per wave)
**Repository:** /Users/dru/DEV/apps/abledumb

---

## Context

Wave 1 of the original 52-task swarm produced ~12.5K lines of code. Audit found:
- **6K lines worth keeping** (mocks, factories, vite/turbo config, prompt builder, schemas)
- **6.5K lines to discard** (enterprise routing, health checks, redundant validation, broken ESLint)
- Sync gate FAILED: 371 ESLint errors, 56 test failures, 3 TypeScript errors
- Core problem: Built enterprise infrastructure instead of product features

This reboot cherry-picks the valuable pieces, discards the rest, and redirects effort toward features users can see and hear.

---

## Wave 0: Foundation Reset (Sequential - 1 agent)

**Purpose:** Clean the workspace, cherry-pick keepers, establish a working baseline.

### Task 0.1: Branch & Clean
```
AGENT: foundation-reset
FILES_TOUCHED:
  - git operations only (branch, stash, checkout)
  - package.json (restore if needed)
  - pnpm-lock.yaml (regenerate)
INSTRUCTIONS:
  1. Create branch: `git checkout -b reboot/v2`
  2. Stash ALL uncommitted Wave 1 changes: `git stash push -m "wave1-raw-output"`
  3. Verify clean state: `git status` shows nothing
  4. Create working branch from clean main: `git checkout -b feat/reboot-foundation`
  5. Apply stash WITHOUT committing: `git stash pop`
  6. Now selectively stage ONLY the keepers (see Task 0.2)
```

### Task 0.2: Cherry-Pick Keepers
```
AGENT: foundation-reset (continued)
KEEP AND STAGE these files:
  # Test infrastructure (5/5 quality)
  __tests__/mocks/tone.ts
  __tests__/mocks/factories.ts
  __tests__/mocks/ai.mocks.ts

  # Component tests (4/5 quality)
  apps/web/src/components/ErrorBoundary.test.tsx
  apps/web/src/components/TransportBar.test.tsx
  apps/web/src/components/WelcomeOverlay.test.tsx

  # Build config (4/5 quality)
  apps/web/vite.config.ts
  turbo.json
  apps/web/vitest.config.ts
  vitest.config.ts

  # AI package keepers
  packages/ai/src/prompts/builder.ts
  packages/ai/src/prompts/templates.ts
  packages/ai/src/prompts/index.ts
  packages/ai/src/parser/errors.ts
  packages/ai/src/parser/parser.ts
  packages/ai/src/parser/schema.ts
  packages/ai/src/schemas/music-domain.ts
  packages/ai/src/schemas/prompt.ts

  # Package configs (needed for new deps like zod)
  packages/ai/package.json
  packages/ai/tsconfig.json
  package.json (review diff - keep scripts + zod dep, drop husky/lint-staged)

DISCARD (git checkout -- these files):
  eslint.config.js
  .eslintignore
  .husky/
  .autonomous/
  packages/ai/src/routing/         # entire directory
  packages/ai/src/health/          # entire directory
  packages/ai/src/config/          # entire directory
  packages/ai/src/parser/guards.ts # redundant
  packages/ai/src/schemas/validation.ts  # wraps zod
  docs/reports/dependency-audit-report.md
  docs/adr/
  docs/TROUBLESHOOTING.md
  CONTRIBUTING.md changes
  README.md changes
  apps/web/src/components/__tests__/  # broken tests (jest-dom issue)
  apps/web/src/__tests__/
  packages/core/src/__tests__/
  packages/audio-engine/src/__tests__/
  packages/ui/src/__tests__/
  packages/ui/src/state/__tests__/
```

### Task 0.3: Fix Broken Foundations
```
AGENT: foundation-reset (continued)
FIXES:
  1. Root vitest.config.ts: Add setupFiles that imports @testing-library/jest-dom/vitest
  2. Create shared test setup: __tests__/setup.ts
     - Import @testing-library/jest-dom/vitest
     - Import cleanup from @testing-library/react
     - Mock window.matchMedia, ResizeObserver, AudioContext
  3. All package vitest.config.ts files: Add setupFiles pointing to root setup
  4. Fix packages/ai/src/parser/parser.ts: Remove any imports from deleted files
     - Remove import of guards.ts functions
     - Replace with inline checks or simplify
  5. Run: pnpm typecheck - must pass with 0 errors
  6. Run: pnpm vitest run - all kept tests must pass
  7. Commit: "feat: reboot foundation - cherry-pick Wave 1 keepers"
```

**SYNC GATE 0:**
- [ ] `pnpm typecheck` passes (0 errors)
- [ ] `pnpm vitest run` passes (0 failures)
- [ ] git log shows clean commit on feat/reboot-foundation
- [ ] No files from DISCARD list are present

---

## Wave 1: Waveform Visualization (3 parallel agents)

**Purpose:** Users can SEE their music. Highest-impact missing feature.

### Task 1.1: Waveform Data Pipeline
```
AGENT: waveform-data
CREATES:
  packages/audio-engine/src/waveform/peaks.ts
  packages/audio-engine/src/waveform/index.ts
  packages/audio-engine/src/waveform/__tests__/peaks.test.ts
DEPENDS_ON: Wave 0 complete
INSTRUCTIONS:
  Build a peak extraction utility that:
  1. Takes a Tone.js AudioBuffer (or raw Float32Array)
  2. Computes min/max peaks at configurable resolution
  3. Supports multi-resolution cache (mipmap approach):
     - Level 0: 512 samples/pixel (zoomed in)
     - Level 1: 1024 samples/pixel
     - Level 2: 2048 samples/pixel
     - Level 3: 4096 samples/pixel (overview)
  4. Returns typed array of {min, max} pairs for efficient rendering
  5. Runs in a Web Worker if available (with fallback to main thread)
  6. Caches results keyed by sound ID + resolution level

  Interface:
  ```typescript
  export interface PeakData {
    peaks: Float32Array;  // interleaved [min, max, min, max, ...]
    length: number;       // number of peak pairs
    samplesPerPixel: number;
    duration: number;     // seconds
  }

  export function extractPeaks(
    buffer: AudioBuffer | Float32Array,
    samplesPerPixel: number,
    channel?: number
  ): PeakData;

  export class PeakCache {
    get(soundId: string, samplesPerPixel: number): PeakData | null;
    set(soundId: string, data: PeakData): void;
    clear(): void;
  }
  ```

  Write tests that verify:
  - Peak extraction produces correct min/max for known waveforms
  - Cache hit/miss works
  - Multi-resolution levels are consistent
SUCCESS_CRITERIA:
  - extractPeaks() processes a 30s buffer in <50ms
  - Tests pass
  - No Tone.js dependency in peaks.ts (pure Web Audio API)
```

### Task 1.2: Waveform Canvas Renderer
```
AGENT: waveform-renderer
CREATES:
  apps/web/src/components/Waveform.tsx
  apps/web/src/components/Waveform.test.tsx
  apps/web/src/hooks/useWaveformRenderer.ts
DEPENDS_ON: Task 1.1 (PeakData interface - can stub initially)
INSTRUCTIONS:
  Build a Canvas 2D waveform renderer as a React component:

  1. Component: <Waveform peaks={PeakData} width={number} height={number} />
     Props:
     - peaks: PeakData from extraction pipeline
     - width/height: pixel dimensions
     - color: string (default: track color or '#4ade80')
     - style: 'filled' | 'bars' | 'outline' (default: 'filled')
     - opacity: number (default: 0.8)
     - playbackPosition?: number (0-1, draws playhead line)
     - selection?: {start: number, end: number} (highlight region)
     - onClick?: (position: number) => void (click-to-seek)

  2. Rendering approach:
     - Use <canvas> element with useRef
     - Draw in requestAnimationFrame only when peaks/dimensions change
     - Filled style: draw path from top peaks, then bottom peaks, fill
     - Use devicePixelRatio for crisp rendering on retina displays
     - Memoize canvas drawing with useMemo on peaks data

  3. Performance requirements:
     - Must render 100 waveforms on screen without frame drops
     - Use React.memo to prevent unnecessary re-renders
     - Canvas should NOT re-draw on every parent render

  4. Interaction:
     - Click on waveform → calculate position from click X → call onClick
     - Hover shows time tooltip (optional, can be a later enhancement)

  Write tests that verify:
  - Component renders without crashing
  - Canvas element is created with correct dimensions
  - onClick fires with correct normalized position
  - Different styles render (snapshot tests OK here)
SUCCESS_CRITERIA:
  - Renders 100 waveforms at 60fps (test with React DevTools profiler)
  - Tests pass
  - Works with empty peaks (shows empty track lane)
```

### Task 1.3: TrackList Waveform Integration
```
AGENT: waveform-integration
MODIFIES:
  apps/web/src/components/TrackList.tsx
CREATES:
  apps/web/src/hooks/useClipWaveform.ts
DEPENDS_ON: Tasks 1.1 + 1.2
INSTRUCTIONS:
  Integrate waveforms into the existing TrackList component:

  1. Create useClipWaveform hook:
     ```typescript
     function useClipWaveform(soundId: string | null, width: number): PeakData | null
     ```
     - Looks up the AudioBuffer for the sound from the audio engine
     - Calls extractPeaks at appropriate resolution for current zoom level
     - Returns cached peaks or null while loading
     - Listens to zoom changes from UIStore to recompute resolution

  2. In TrackList.tsx, for each clip rendered in the BeatGrid:
     - Replace the current solid-color clip rectangle with <Waveform />
     - Pass clip's sound peaks + track color
     - Size waveform to match clip width (based on duration * pixelsPerBeat)
     - Keep the clip label overlay on top of waveform
     - Keep drag handles at clip edges

  3. Handle edge cases:
     - Clip with no sound loaded → show loading skeleton
     - Clip with sound but peaks not yet computed → show solid color (current)
     - Very short clips → don't render waveform, just color block
     - Zoomed out far → use lower resolution peaks

  4. Performance:
     - Only compute waveforms for clips visible in viewport
     - Use IntersectionObserver or viewport bounds from UIStore
     - Unmount Waveform components for off-screen clips
SUCCESS_CRITERIA:
  - Clips show waveforms instead of solid rectangles
  - Zoom in/out changes waveform resolution smoothly
  - 50+ clips on screen render without jank
  - Clips without sounds still render correctly
```

**SYNC GATE 1:**
- [ ] `pnpm typecheck` passes
- [ ] `pnpm vitest run` passes
- [ ] Visual verification: clips show waveforms in the UI
- [ ] Commit: "feat: waveform visualization for timeline clips"

---

## Wave 2: Effects UI (3 parallel agents)

**Purpose:** Wire existing audio effect code to visible UI controls. The effects engine EXISTS but has no UI.

### Task 2.1: Effect Controls Component
```
AGENT: effects-ui
CREATES:
  apps/web/src/components/effects/EffectKnob.tsx
  apps/web/src/components/effects/EffectSlot.tsx
  apps/web/src/components/effects/EffectRack.tsx (rewrite from scratch)
  apps/web/src/components/effects/EffectPresets.tsx
  apps/web/src/components/effects/__tests__/EffectKnob.test.tsx
DEPENDS_ON: Wave 0 complete
INSTRUCTIONS:
  Build the effect control UI:

  1. EffectKnob: Rotary knob component
     - Props: value (0-1), onChange, label, unit (dB, ms, Hz, %)
     - Drag up/down to change value
     - Double-click to reset to default
     - Displays value with unit below knob
     - Use CSS transforms for rotation (not canvas)
     - Size: 48x48px knob, 48x72px with label

  2. EffectSlot: Single effect in the chain
     - Props: effectType, parameters, bypass, onParameterChange, onBypass, onRemove
     - Header: effect name + bypass toggle + remove button
     - Body: grid of EffectKnobs for each parameter
     - Collapsed/expanded state
     - Visual indicator when bypassed (grayed out)
     - Effect types and their parameters:
       * Reverb: decay (0.1-10s), wet (0-1), preDelay (0-0.1s)
       * Delay: delayTime (0.01-1s), feedback (0-0.95), wet (0-1)
       * EQ3: low (-24 to +24dB), mid (-24 to +24dB), high (-24 to +24dB), lowFrequency, highFrequency
       * Compressor: threshold (-60 to 0dB), ratio (1-20), attack (0-1s), release (0-1s)
       * Chorus: frequency (0.1-10Hz), depth (0-1), wet (0-1)
       * Distortion: distortion (0-1), wet (0-1)
       * Filter: frequency (20-20000Hz), type (lowpass/highpass/bandpass), Q (0.1-20)

  3. EffectRack: Per-track effect chain
     - Props: trackId
     - Reads effects from ProjectStore for this track
     - Renders EffectSlots in chain order
     - "Add Effect" dropdown at bottom
     - Drag to reorder effects (optional, nice-to-have)

  4. EffectPresets: Save/load effect chain configurations
     - Built-in presets: "Vocal Plate", "Slapback Delay", "Warm EQ", "Bus Compressor"
     - Save current chain as custom preset
     - Load preset replaces current chain
SUCCESS_CRITERIA:
  - Knobs respond to drag
  - Effect parameters display correctly
  - Bypass toggles visually
  - At least 4 built-in presets
```

### Task 2.2: Effect Engine Bridge
```
AGENT: effects-bridge
CREATES:
  apps/web/src/hooks/useTrackEffects.ts
  apps/web/src/hooks/useEffectSync.ts
MODIFIES:
  apps/web/src/context/AudioEngineContext.tsx (add effect sync)
DEPENDS_ON: Wave 0 complete
INSTRUCTIONS:
  Bridge Zustand state ↔ Tone.js effect instances:

  1. useTrackEffects(trackId) hook:
     - Reads track effects from ProjectStore
     - Returns effect list with current parameter values
     - Provides: addEffect(type), removeEffect(id), updateParam(effectId, param, value), toggleBypass(id), reorderEffects(ids)
     - Each mutation updates BOTH:
       a) ProjectStore (for persistence + undo/redo)
       b) Audio engine effect instance (for real-time audio)

  2. useEffectSync hook:
     - On mount: reads ProjectStore effects, creates matching Tone.js effect instances
     - On ProjectStore change: diffs effects, creates/removes/updates Tone.js instances
     - On unmount: disposes Tone.js effect instances
     - Handles the chain order: reconnects nodes when effects are reordered

  3. In AudioEngineContext:
     - Add subscription to ProjectStore effect changes
     - When track effects change: call engine.updateEffectChain(trackId, effects)
     - Use debounce (16ms) for rapid knob changes to prevent audio glitches

  Key challenge: Parameter changes need to be SMOOTH (use Tone.js .rampTo() for
  continuous params like frequency, gain). Don't set values directly - ramp over 10ms.
SUCCESS_CRITERIA:
  - Turning a knob changes the audio in real-time
  - Adding/removing effects updates audio chain immediately
  - Bypass stops effect processing
  - Undo/redo on effect changes works (Zustand zundo)
  - No audio glitches during parameter changes
```

### Task 2.3: Mixer View
```
AGENT: mixer-view
CREATES:
  apps/web/src/components/MixerView.tsx (rewrite from scratch)
  apps/web/src/components/mixer/ChannelStrip.tsx
  apps/web/src/components/mixer/MasterStrip.tsx
MODIFIES:
  apps/web/src/components/TrackList.tsx (add toggle to show effect rack inline)
  packages/ui/src/state/ui.ts (add mixer view state)
DEPENDS_ON: Tasks 2.1 + 2.2
INSTRUCTIONS:
  Build a mixer console view:

  1. MixerView: Full-width mixer console
     - Horizontal row of ChannelStrips (one per track)
     - MasterStrip at the right end
     - Scrollable horizontally when many tracks
     - Toggle via existing view system in UIStore

  2. ChannelStrip: Per-track vertical strip
     - Track name at top (editable)
     - Effect rack (collapsed, expandable)
     - Pan knob (center)
     - Volume fader (vertical slider, -inf to +6dB)
     - Mute / Solo / Arm buttons
     - Level meter (VU style, green/yellow/red)
     - Track color indicator

  3. MasterStrip:
     - Master volume fader
     - Master level meter (stereo L/R)
     - Master effects chain (limiter always on)
     - Peak hold indicator
     - Clip warning (red flash when clipping)

  4. Add view toggle:
     - In UIStore: add 'mixer' to ViewMode type
     - In App.tsx or layout: render MixerView when view === 'mixer'
     - Keyboard shortcut: 'X' to toggle mixer view
SUCCESS_CRITERIA:
  - Mixer shows all tracks as channel strips
  - Faders control volume in real-time
  - Meters animate with audio levels
  - Effects rack expandable per channel
  - View toggle works with keyboard shortcut
```

**SYNC GATE 2:**
- [ ] `pnpm typecheck` passes
- [ ] `pnpm vitest run` passes
- [ ] Visual: effect knobs change audio in real-time
- [ ] Visual: mixer view shows all tracks with meters
- [ ] Commit: "feat: effects UI + mixer view"

---

## Wave 3: AI Sound Generation (3 parallel agents)

**Purpose:** "Make me a techno kick" → synthesized sound. Extends AI from arrangement to creation.

### Task 3.1: Sound Generation Prompts
```
AGENT: sound-gen-prompts
CREATES:
  packages/ai/src/prompts/sound-generation.ts
  packages/ai/src/schemas/synth-params.ts
  packages/ai/src/prompts/__tests__/sound-generation.test.ts
DEPENDS_ON: Wave 0 complete
INSTRUCTIONS:
  Create the prompt engineering layer for sound generation:

  1. synth-params.ts: Zod schemas for all Tone.js synth types
     ```typescript
     // One schema per synth type with valid ranges
     const MembraneSynthSchema = z.object({
       type: z.literal('MembraneSynth'),
       pitchDecay: z.number().min(0).max(0.5).default(0.05),
       octaves: z.number().min(0.5).max(8).default(10),
       oscillator: z.object({ type: z.enum(['sine', 'square', 'sawtooth', 'triangle']) }),
       envelope: z.object({
         attack: z.number().min(0.001).max(2).default(0.001),
         decay: z.number().min(0.01).max(5).default(0.4),
         sustain: z.number().min(0).max(1).default(0.01),
         release: z.number().min(0.01).max(5).default(1.4),
       }),
     });

     // Similar for: MonoSynth, FMSynth, AMSynth, NoiseSynth, PolySynth, Synth
     // Union discriminated by 'type' field
     const SynthConfigSchema = z.discriminatedUnion('type', [...]);

     // Effects to layer on the generated sound
     const SoundEffectsSchema = z.object({
       reverb: z.optional(z.object({ decay: z.number(), wet: z.number() })),
       delay: z.optional(z.object({ delayTime: z.number(), feedback: z.number(), wet: z.number() })),
       distortion: z.optional(z.object({ distortion: z.number(), wet: z.number() })),
       filter: z.optional(z.object({ frequency: z.number(), type: z.string() })),
       eq: z.optional(z.object({ low: z.number(), mid: z.number(), high: z.number() })),
       compressor: z.optional(z.object({ threshold: z.number(), ratio: z.number() })),
     });

     const GeneratedSoundSchema = z.object({
       name: z.string(),
       synth: SynthConfigSchema,
       effects: SoundEffectsSchema.optional(),
       note: z.string().default('C3'),   // trigger note
       duration: z.string().default('8n'), // note duration
       velocity: z.number().min(0).max(1).default(0.8),
     });
     ```

  2. sound-generation.ts: System prompt + few-shot examples
     - System prompt: "You are an expert sound designer. Given a natural language
       description, generate Tone.js synthesizer parameters. Respond ONLY with valid
       JSON matching the schema. Do not include explanation."
     - Few-shot examples (at least 8):
       * "deep techno kick" → MembraneSynth with short decay, sine osc
       * "crispy hi-hat" → NoiseSynth with very short envelope, highpass filter
       * "warm analog bass" → MonoSynth with sawtooth, low filter, slight distortion
       * "ethereal pad" → PolySynth with slow attack, reverb, chorus
       * "punchy snare" → NoiseSynth + MembraneSynth layered
       * "acid 303 bass" → MonoSynth with sawtooth, resonant filter
       * "bright pluck" → FMSynth with fast decay, no sustain
       * "ambient texture" → FMSynth with slow attack, long reverb, delay
     - Temperature recommendation per request type (0.1 for drums, 0.3 for synths, 0.5 for experimental)

  3. Tests:
     - Validate all few-shot examples parse through GeneratedSoundSchema
     - Test that prompt builder correctly formats system + examples + user request
     - Test schema rejects invalid params (out of range values)
SUCCESS_CRITERIA:
  - All 8 few-shot examples validate through Zod schema
  - Schema rejects oscillator type 'invalid', decay of -1, etc.
  - Prompt template is <2000 tokens (efficient for Ollama)
```

### Task 3.2: Sound Generation Engine
```
AGENT: sound-gen-engine
CREATES:
  packages/audio-engine/src/synth/SoundGenerator.ts
  packages/audio-engine/src/synth/SoundGenerator.test.ts
DEPENDS_ON: Task 3.1 (GeneratedSoundSchema type)
INSTRUCTIONS:
  Build the engine that turns synth configs into playable sounds:

  1. SoundGenerator class:
     ```typescript
     class SoundGenerator {
       // Create a Tone.js synth from a validated config
       createSynth(config: GeneratedSoundConfig): Tone.Synth | Tone.MembraneSynth | ...;

       // Create effect chain from config
       createEffects(effects: SoundEffectsConfig): Tone.ToneAudioNode[];

       // Generate a sound: create synth + effects, trigger note, record to buffer
       async generateSound(config: GeneratedSoundConfig): Promise<AudioBuffer>;

       // Preview: play the sound without recording
       preview(config: GeneratedSoundConfig): void;

       // Stop preview
       stopPreview(): void;

       // Render to buffer (offline rendering for saving)
       async renderToBuffer(config: GeneratedSoundConfig, duration: number): Promise<AudioBuffer>;
     }
     ```

  2. Key implementation details:
     - Use Tone.Offline for renderToBuffer (doesn't play through speakers)
     - Preview plays through main output with auto-stop after duration
     - createSynth maps discriminated union type to correct Tone.js constructor
     - createEffects chains nodes in order: synth → effects → destination
     - Dispose all nodes after rendering (prevent memory leaks)

  3. AudioBuffer → Sound integration:
     - After generating a buffer, create a Tone.Player from it
     - Add to SoundsStore with generated name + "ai-generated" tag
     - Make it available for dragging onto timeline

  4. Tests:
     - Mock Tone.js (use existing tone.ts mocks)
     - Test that each synth type creates correct constructor
     - Test that effects chain is connected in order
     - Test disposal on cleanup
SUCCESS_CRITERIA:
  - Can create any of 7 Tone.js synth types from config
  - Effects chain connects correctly
  - Preview plays and auto-stops
  - renderToBuffer produces non-silent AudioBuffer
  - No memory leaks (all nodes disposed after use)
```

### Task 3.3: Sound Generation UI
```
AGENT: sound-gen-ui
CREATES:
  apps/web/src/components/SoundGenerator.tsx
  apps/web/src/components/SoundGenerator.test.tsx
  apps/web/src/hooks/useSoundGeneration.ts
MODIFIES:
  apps/web/src/components/AIPanel.tsx (add sound generation tab/mode)
DEPENDS_ON: Tasks 3.1 + 3.2
INSTRUCTIONS:
  Build the user-facing sound generation interface:

  1. SoundGenerator component:
     - Text input: "Describe the sound you want..."
     - Generate button (sends to LLM, shows loading spinner)
     - Preview button (plays the generated sound)
     - Regenerate button (try again with same prompt)
     - Tweak panel: shows generated params as editable knobs
       * Knobs for key params: attack, decay, sustain, release
       * Oscillator type selector
       * Filter frequency knob
       * Effect wet/dry knobs
     - "Add to Library" button → saves to SoundsStore
     - Recent generations list (last 10, with replay)

  2. useSoundGeneration hook:
     ```typescript
     function useSoundGeneration() {
       return {
         generate: (description: string) => Promise<GeneratedSoundConfig>,
         preview: (config: GeneratedSoundConfig) => void,
         stopPreview: () => void,
         addToLibrary: (config: GeneratedSoundConfig, name: string) => void,
         isGenerating: boolean,
         currentConfig: GeneratedSoundConfig | null,
         error: string | null,
         recentGenerations: GeneratedSoundConfig[],
       };
     }
     ```
     - Calls AI service with sound-generation prompt
     - Validates response through Zod schema
     - Clamps any out-of-range values (defensive)
     - Falls back to default sound if LLM returns garbage

  3. AIPanel integration:
     - Add tabs: "Arrange" | "Generate Sound"
     - Arrange tab = current chat interface
     - Generate Sound tab = SoundGenerator component
     - Quick suggestions update per tab context

  4. Flow: User types "deep techno kick" → LLM returns synth params →
     validate through Zod → preview sound → user tweaks knobs →
     "Add to Library" → sound appears in sidebar → drag onto timeline
SUCCESS_CRITERIA:
  - User can type a description and hear a generated sound
  - Tweak knobs change the sound in real-time
  - Generated sounds appear in library sidebar
  - Works with Ollama (local, free) as primary provider
  - Graceful fallback if LLM response is invalid
```

**SYNC GATE 3:**
- [ ] `pnpm typecheck` passes
- [ ] `pnpm vitest run` passes
- [ ] Demo: type "techno kick", hear a kick drum
- [ ] Demo: tweak knobs, sound changes
- [ ] Demo: add to library, drag onto timeline
- [ ] Commit: "feat: AI sound generation from natural language"

---

## Wave 4: Recording & Polish (3 parallel agents)

**Purpose:** Users can record audio input. Plus polish from earlier waves.

### Task 4.1: Audio Recording
```
AGENT: recording
CREATES:
  packages/audio-engine/src/recorder.ts
  apps/web/src/components/RecordingControls.tsx
  apps/web/src/hooks/useRecording.ts
MODIFIES:
  apps/web/src/components/TransportBar.tsx (add record button)
  packages/ui/src/state/transport.ts (add recording state)
INSTRUCTIONS:
  1. recorder.ts:
     - Use MediaRecorder API + Tone.js UserMedia
     - Request microphone permission
     - Record to AudioBuffer
     - Support input device selection
     - Level metering during recording (RMS + peak)
     - Count-in option (4 beats before recording starts)

  2. RecordingControls:
     - Record button (red, pulsing when active)
     - Input device dropdown
     - Input level meter
     - Monitor toggle (hear yourself while recording)
     - Count-in toggle

  3. useRecording hook:
     - startRecording(trackId) → records to track
     - stopRecording() → creates clip from recording
     - inputLevel: number (0-1, updates at 60fps)
     - isRecording: boolean
     - devices: MediaDeviceInfo[]

  4. Integration:
     - Transport record button arms recording
     - Press play while armed → starts recording after count-in
     - Stop → clip created at current position on armed track
     - New sound added to library from recording
SUCCESS_CRITERIA:
  - Can record microphone input
  - Recording creates a clip on the timeline
  - Input level meter works during recording
  - Count-in plays 4 metronome clicks before recording starts
```

### Task 4.2: Project Templates
```
AGENT: templates
CREATES:
  packages/core/src/templates/index.ts
  packages/core/src/templates/lo-fi-hip-hop.ts
  packages/core/src/templates/techno-4-on-floor.ts
  packages/core/src/templates/ambient-pad.ts
  packages/core/src/templates/drum-and-bass.ts
MODIFIES:
  apps/web/src/components/WelcomeOverlay.tsx (add template selection)
  packages/ui/src/state/project.ts (add loadTemplate action)
INSTRUCTIONS:
  1. Each template is a partial Project with:
     - Pre-configured tracks (names, colors, instruments)
     - BPM and time signature
     - Suggested sounds
     - 4-8 bar starter pattern with clips

  2. Templates:
     - Lo-fi Hip-Hop: 75 BPM, 4 tracks (drums, bass, keys, vinyl crackle)
     - Techno: 128 BPM, 4 tracks (kick, hats, bass, synth)
     - Ambient: 90 BPM, 3 tracks (pad, texture, bells)
     - Drum & Bass: 174 BPM, 4 tracks (break, bass, reese, pads)

  3. WelcomeOverlay:
     - Replace single "Quick Start" with template grid
     - Each template shows name, BPM, track count, genre icon
     - Click → loads template → closes overlay
     - Keep "Blank Project" option
SUCCESS_CRITERIA:
  - 4 templates load correctly with pre-arranged clips
  - Templates play back with correct sounds
  - WelcomeOverlay shows template grid
```

### Task 4.3: Test Coverage & Cleanup
```
AGENT: test-cleanup
CREATES:
  packages/core/src/__tests__/types.test.ts
  packages/ui/src/state/__tests__/project.test.ts
  packages/ui/src/state/__tests__/transport.test.ts
  packages/audio-engine/src/__tests__/engine.test.ts
MODIFIES:
  apps/web/src/components/__tests__/ (fix broken tests from Wave 1)
  All vitest.config.ts files (ensure jest-dom setup is correct)
INSTRUCTIONS:
  1. Fix ALL remaining test failures
  2. Add store tests:
     - ProjectStore: addTrack, removeTrack, addClip, moveClip, undo/redo
     - TransportStore: play/pause/stop, seek, loop, tap tempo
  3. Add engine tests (using Tone.js mocks):
     - ToneAudioEngine: initialize, add/remove track, play/stop
     - ClipScheduler: schedule clip, stop, dispose
  4. Ensure ALL tests pass: `pnpm vitest run`
  5. Run coverage: aim for >50% on core packages
SUCCESS_CRITERIA:
  - 0 test failures
  - >50% coverage on packages/core, packages/ui, packages/audio-engine
  - All Wave 1-4 features have at least basic test coverage
```

**SYNC GATE 4 (FINAL):**
- [ ] `pnpm typecheck` passes (0 errors)
- [ ] `pnpm vitest run` passes (0 failures, >50% coverage)
- [ ] Feature demo: waveforms visible on timeline
- [ ] Feature demo: effects knobs change audio
- [ ] Feature demo: mixer view with meters
- [ ] Feature demo: "make a kick" → hear a kick
- [ ] Feature demo: record microphone → clip on timeline
- [ ] Feature demo: load template → hear arrangement
- [ ] Commit all, squash-merge to main
- [ ] Create PR: "Abledumb Reboot v2: Waveforms, Effects, AI Sound Gen, Recording"

---

## Execution Summary

| Wave | Agents | Tasks | Focus |
|------|--------|-------|-------|
| 0 | 1 (sequential) | 3 | Clean slate, cherry-pick, fix foundations |
| 1 | 3 (parallel) | 3 | Waveform visualization |
| 2 | 3 (parallel) | 3 | Effects UI + Mixer |
| 3 | 3 (parallel) | 3 | AI sound generation |
| 4 | 3 (parallel) | 3 | Recording, templates, test coverage |

**Total: 15 tasks, 13 Sonnet agents (3 per wave after Wave 0)**

### Agent Specifications
- **Model:** Claude Sonnet (cost-effective for implementation)
- **Context:** Each agent gets ONLY its task spec + relevant file contents
- **No cross-talk:** Agents don't share context between tasks
- **File locks:** No two agents in the same wave touch the same file (conflicts prevented by design)
- **Sync gates:** All agents in a wave must pass before next wave starts

### Estimated Cost
- Wave 0: ~$0.50 (1 agent, sequential)
- Waves 1-4: ~$1.50 each (3 agents × ~$0.50 per agent)
- **Total: ~$6.50** for complete reboot

### Risk Mitigation
- Each wave has a sync gate with typecheck + test verification
- If a wave fails, only that wave's work is reverted
- Wave 0 creates a clean commit to fall back to
- No agent touches files outside its declared scope
- Integration tasks (*.3) depend on their wave's other tasks

---

## File Lock Matrix (Conflict Prevention)

### Wave 1 (no conflicts)
| Agent | Creates | Modifies |
|-------|---------|----------|
| waveform-data | packages/audio-engine/src/waveform/* | - |
| waveform-renderer | apps/web/src/components/Waveform.tsx, hooks/useWaveformRenderer.ts | - |
| waveform-integration | apps/web/src/hooks/useClipWaveform.ts | apps/web/src/components/TrackList.tsx |

### Wave 2 (no conflicts)
| Agent | Creates | Modifies |
|-------|---------|----------|
| effects-ui | apps/web/src/components/effects/* | - |
| effects-bridge | apps/web/src/hooks/useTrackEffects.ts, useEffectSync.ts | AudioEngineContext.tsx |
| mixer-view | apps/web/src/components/MixerView.tsx, mixer/* | ui.ts (add view state) |

### Wave 3 (no conflicts)
| Agent | Creates | Modifies |
|-------|---------|----------|
| sound-gen-prompts | packages/ai/src/prompts/sound-generation.ts, schemas/synth-params.ts | - |
| sound-gen-engine | packages/audio-engine/src/synth/SoundGenerator.ts | - |
| sound-gen-ui | apps/web/src/components/SoundGenerator.tsx, hooks/useSoundGeneration.ts | AIPanel.tsx |

### Wave 4 (no conflicts)
| Agent | Creates | Modifies |
|-------|---------|----------|
| recording | packages/audio-engine/src/recorder.ts, RecordingControls.tsx | TransportBar.tsx, transport.ts |
| templates | packages/core/src/templates/* | WelcomeOverlay.tsx, project.ts |
| test-cleanup | various __tests__/* | vitest.config.ts files |

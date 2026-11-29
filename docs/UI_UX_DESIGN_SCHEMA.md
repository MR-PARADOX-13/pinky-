# MASTER UI/UX DESIGN SCHEMA
## Linux Voice-First Dictation Application
### Design Reference: Wispr Flow × Linear × Raycast

> Pasted by the user on 2026-11-28 for the Phase 3 GUI. Not yet implemented.
> Flag before starting: this schema's component definitions (e.g. `WaveformProps`
> as a TypeScript interface, "Button/IconButton/Dropdown" component library)
> assume a web-tech shell (React/Tauri/Electron-style), while `PINKY_FLOW_ARCHITECTURE.md`
> plans the Phase 3 GUI as native GTK4/Libadwaita. Resolve that mismatch with the
> user before building: either adapt this schema's tokens/states/flows to
> GTK4/Libadwaita widgets, or confirm the GUI shell is actually web-tech-based.

---

# 0. PRIMARY OBJECTIVE

Design and implement a premium Linux desktop voice-dictation application inspired by the visual language and interaction patterns of:

1. Wispr Flow — floating dictation interface and voice-first UX.
2. Linear — typography, spacing, navigation, and dashboard design.
3. Raycast — keyboard-first interaction, command palette, and desktop-native experience.

The objective is NOT to create a direct visual clone.

Build an original, recognizable product identity that retains the best usability principles of these applications.

The application must feel:
- Premium
- Minimal
- Modern
- Lightweight
- Professional
- Responsive
- Keyboard-first
- Voice-centric
- Native to Linux

Avoid generic AI dashboard aesthetics.

# 1. DESIGN PHILOSOPHY

## 1.1 Core principles

- Voice interaction must be the primary experience.
- The floating dictation interface must remain visually compact.
- The main dashboard must never compete with the dictation workflow.
- Every component must have a meaningful interaction.
- Minimize unnecessary visual elements.
- Prefer whitespace over excessive borders.
- Use consistent spacing and typography.
- Keep frequently used actions accessible.
- Provide immediate visual feedback for every voice-related operation.

## 1.2 Design priorities

Priority 1: Floating dictation experience.
Priority 2: Recording and transcription states.
Priority 3: Text insertion feedback.
Priority 4: Main dashboard.
Priority 5: History management.
Priority 6: Settings and configuration.
Priority 7: Onboarding.

# 2. GLOBAL DESIGN TOKENS

Use centralized design tokens. Do not hardcode unrelated colors or spacing values throughout individual components.

## 2.1 Light theme

```css
:root {
  --background: #FFFFFF;
  --surface: #F6F6F5;
  --surface-hover: #EEEEED;
  --surface-elevated: #FFFFFF;

  --text-primary: #171717;
  --text-secondary: #777777;
  --text-muted: #A0A0A0;

  --border: #E8E8E8;
  --border-strong: #D5D5D5;

  --accent: #FF765E;
  --accent-hover: #F2644B;

  --success: #23864B;
  --warning: #D99B42;
  --danger: #E05252;
}
```

## 2.2 Dark theme

```css
[data-theme="dark"] {
  --background: #111111;
  --surface: #1C1C1C;
  --surface-hover: #282828;
  --surface-elevated: #222222;

  --text-primary: #F5F5F5;
  --text-secondary: #A0A0A0;
  --text-muted: #777777;

  --border: #303030;
  --border-strong: #414141;

  --accent: #FF806B;
  --accent-hover: #FF9785;

  --success: #56B77C;
  --warning: #E2B45E;
  --danger: #F06B6B;
}
```

These are initial product palette suggestions, not official Wispr brand specifications.

## 2.3 Typography

Preferred font: Inter.

Alternative: Geist.

Typography scale:

| Token | Size | Weight |
|---|---:|---|
| Display | 30px | 600 |
| H1 | 26px | 600 |
| H2 | 20px | 600 |
| H3 | 16px | 600 |
| Body | 14px | 400 |
| Secondary | 13px | 400 |
| Caption | 12px | 400 |
| Micro | 11px | 500 |

Requirements:
- Use consistent line heights.
- Avoid unnecessarily bold text.
- Use tabular numerals for statistics.
- Maintain readable contrast.
- Avoid mixing too many font families.

## 2.4 Spacing scale

Use a 4px base spacing system.

```text
4px   = XS
8px   = SM
12px  = MD
16px  = LG
20px  = XL
24px  = 2XL
32px  = 3XL
40px  = 4XL
48px  = 5XL
64px  = 6XL
```

## 2.5 Radius system

```text
Small controls: 8px
Inputs: 10px
Cards: 12px
Dialogs: 16px
Floating panels: 20px
Floating dictation bar: 28px
Pills: 999px
```

## 2.6 Elevation

Use subtle shadows.

```css
--shadow-sm: 0 2px 8px rgba(0,0,0,0.04);
--shadow-md: 0 6px 20px rgba(0,0,0,0.08);
--shadow-lg: 0 12px 36px rgba(0,0,0,0.12);
```

Do not use excessive glassmorphism.

# 3. GLOBAL APPLICATION LAYOUT

The application consists of two independent visual environments.

A. Main desktop application.
B. Global floating dictation interface.

These must be implemented as separate UI components/windows where supported by the chosen Linux framework.

## 3.1 Main application dimensions

Suggested layout:

```text
Sidebar: 220–240px
Main content: Flexible
Content padding: 28–36px
Minimum window width: 900px
Minimum window height: 600px
```

## 3.2 Sidebar

Navigation:

- Home
- History
- Dictionary
- Snippets
- Writing Styles
- Languages
- Settings

Bottom section:

- Help and support
- Application version
- Account or local profile
- User preferences

Design requirements:
- Fixed-width sidebar.
- Minimal icons.
- Clear active navigation indicator.
- Subtle hover background.
- Consistent icon sizing.
- Avoid excessive navigation nesting.

# 4. FLOATING DICTATION BAR

CRITICAL COMPONENT.

This is the most important visual and interaction component.

The floating bar should be inspired by Wispr Flow's compact floating recording experience.

## 4.1 Default appearance

```text
        ┌─────────────────────────────┐
        │   🎙   Ready to dictate     │
        └─────────────────────────────┘
```

Requirements:
- Compact floating pill.
- Rounded container.
- Subtle shadow.
- Always-on-top when recording.
- No unnecessary application chrome.
- Smooth entrance and exit.
- Configurable screen positioning.
- Must not permanently obstruct other applications.

Suggested dimensions:

```text
Width: 240–360px
Height: 56–68px
Radius: 28–34px
```

## 4.2 Floating bar states

Implement the following states as a proper state machine.

### STATE 1: IDLE

Display:
- Microphone icon.
- Ready status.
- Optional shortcut hint.

Visual behavior:
- Minimal presence.
- Neutral surface.
- No animated waveform.

### STATE 2: RECORDING

Display:
- Recording indicator.
- Animated audio waveform.
- Listening label.
- Cancel action.

Visual behavior:
- Live waveform responds to actual microphone audio levels.
- Recording indicator uses restrained accent color.
- Smooth waveform transitions.
- Recording duration can be displayed.

### STATE 3: PROCESSING

Display:
- Processing indicator.
- Transcription status.
- Optional progress feedback.

Visual behavior:
- Waveform settles.
- Use subtle progress animation.
- Avoid fake percentage indicators if actual progress is unavailable.

### STATE 4: TRANSCRIPTION COMPLETE

Display:
- Success indicator.
- Text inserted confirmation.
- Optional undo action.

Visual behavior:
- Small confirmation animation.
- Automatically dismiss after a configurable interval.

### STATE 5: ERROR

Display:
- Error icon.
- Short explanation.
- Retry action.

Visual behavior:
- Clearly distinguish recoverable errors.
- Do not display technical stack traces.

### STATE 6: CANCELLED

Display:
- Cancellation confirmation.
- Return to idle.

## 4.3 Floating bar interactions

Support:
- Click to start recording.
- Configurable global keyboard shortcut.
- Push-to-talk.
- Toggle-to-record.
- Cancel recording.
- Stop recording.
- Retry transcription.
- Drag to reposition, if supported.
- Optional waveform visibility setting.

IMPORTANT:
The floating interface must not require the main application window to be open.

# 5. AUDIO WAVEFORM COMPONENT

Create a reusable waveform component.

Requirements:
- Vertical animated bars.
- Dynamic height based on microphone amplitude.
- Smooth interpolation.
- Low CPU overhead.
- No excessive rendering.
- Support reduced-motion preferences.
- Distinguish silence from active speech.

Suggested properties:

```typescript
interface WaveformProps {
  amplitude: number;
  isRecording: boolean;
  isProcessing: boolean;
  barCount?: number;
  sensitivity?: number;
  animationEnabled?: boolean;
}
```

Do not use a permanently looping decorative waveform as a substitute for real audio visualization.

# 6. MAIN DASHBOARD

Design inspiration: Wispr Flow Hub × Linear.

## 6.1 Header

Display:
- Contextual greeting or page title.
- Search.
- Quick dictation action.
- Settings shortcut.

## 6.2 Statistics section

Display:
- Total words dictated.
- Total recordings.
- Time saved, if calculated using a documented estimate.
- Most frequently used language.

Use simple statistical cards.

Avoid oversized charts.

## 6.3 Recent activity

Display:
- Recent dictations.
- Transcript previews.
- Timestamp.
- Duration.
- Language.
- Status.

Use compact rows rather than excessively large cards.

## 6.4 Empty state

When there are no recordings:

- Display a simple microphone illustration or icon.
- Show a short explanation.
- Provide a prominent Start Dictating action.
- Show the keyboard shortcut.

# 7. HISTORY MANAGEMENT

Create a dedicated history interface.

## 7.1 Layout

- Page heading.
- Search bar.
- Date filters.
- Language filter.
- Transcript list.
- Optional transcript preview panel.

## 7.2 Transcript row

Each row contains:

```text
Transcript preview
Recording timestamp
Recording duration
Detected language
Completion status
Contextual actions
```

## 7.3 Actions

- Open transcript.
- Copy text.
- Retry transcription.
- Delete.
- Export.
- Search within transcripts.

## 7.4 Visual behavior

- Compact list.
- Subtle separators.
- Hover-revealed actions.
- Clear selected state.
- Confirmation for destructive operations.
- Consistent date grouping.

# 8. TRANSCRIPTION PREVIEW

Create a readable transcription preview.

## 8.1 Content structure

```text
Transcript

Original speech
[Raw transcription]

Cleaned transcription
[Formatted transcription]

Actions:
Copy
Insert
Retry
Edit
```

## 8.2 Visual requirements

- Readable typography.
- Comfortable line height.
- Minimal toolbar.
- Clear distinction between original and processed text.
- Copy success notification.
- Editable output where appropriate.

Do not automatically modify the user's intended meaning during cleanup.

# 9. SETTINGS INTERFACE

Create categorized settings.

## 9.1 General

- Launch at startup.
- Minimize to background.
- Theme selection.
- Default behavior.
- Notifications.

## 9.2 Audio

- Microphone selection.
- Input sensitivity.
- Audio level indicator.
- Noise processing settings.
- Audio device testing.

## 9.3 Languages

- Primary language.
- Secondary languages.
- Automatic language detection.
- Multilingual transcription.
- Regional language preferences.

## 9.4 Keyboard shortcuts

- Start recording.
- Stop recording.
- Push-to-talk.
- Cancel.
- Open dashboard.

Provide a shortcut recording interface.

## 9.5 AI and transcription

- Transcription model.
- Text cleanup.
- Punctuation.
- Formatting.
- Filler-word removal.
- Custom vocabulary.
- Writing styles.

## 9.6 Privacy

- Local processing status.
- Cloud processing status, where applicable.
- Recording retention.
- Delete history.
- Clear temporary audio.
- Privacy explanation.

## 9.7 Appearance

- Light mode.
- Dark mode.
- System theme.
- Floating bar appearance.
- Animation preferences.
- Compact mode.

# 10. DICTIONARY AND CUSTOM VOCABULARY

Create a clean vocabulary management interface.

Features:
- Add custom words.
- Add technical terms.
- Add names.
- Add abbreviations.
- Import vocabulary.
- Delete entries.
- Search vocabulary.

Visual style:
- Minimal table/list.
- Small add button.
- Inline editing.
- Clear empty state.

# 11. SNIPPETS

Create reusable text snippets.

Features:
- Add snippet.
- Edit snippet.
- Delete snippet.
- Assign trigger.
- Search snippets.
- Categorize snippets.

Each snippet should contain:
- Name.
- Trigger phrase.
- Replacement text.
- Optional category.

# 12. WRITING STYLES

Provide optional text transformation profiles.

Examples:
- Professional.
- Casual.
- Concise.
- Email.
- Academic.
- Technical.

Design requirements:
- Compact selectable style cards.
- Clear active state.
- Short descriptions.
- Preview capability.

# 13. ONBOARDING

Create a progressive onboarding flow.

Steps:

1. Welcome.
2. Microphone selection.
3. Audio test.
4. Language selection.
5. Keyboard shortcut configuration.
6. Desktop permissions.
7. First dictation.
8. Completion.

Requirements:
- One primary task per screen.
- Clear progress indicator.
- Back and continue actions.
- Explain Linux permissions clearly.
- Avoid unnecessary account registration.
- Provide a functional skip option where possible.

# 14. COMPONENT LIBRARY

Create reusable components.

Required components:

```text
Button
IconButton
Input
SearchInput
Dropdown
Select
Toggle
Checkbox
RadioGroup
Tooltip
Popover
Dialog
Toast
Badge
Card
Sidebar
NavigationItem
StatCard
TranscriptRow
TranscriptPreview
Waveform
FloatingDictationBar
RecordingIndicator
LanguageSelector
MicrophoneSelector
ShortcutRecorder
EmptyState
LoadingState
ErrorState
```

All components must use the centralized design tokens.

# 15. ANIMATION SYSTEM

Use restrained animations.

Suggested timings:

```text
Hover: 120–160ms
Button: 100–150ms
Popover: 150–200ms
Panel: 180–250ms
Floating bar: 200–300ms
Success feedback: 150–200ms
```

Animation principles:
- Prefer opacity and transform transitions.
- Avoid unnecessary continuous animations.
- Respect reduced-motion settings.
- Avoid expensive blur effects.
- Keep waveform updates efficient.
- Never block recording while an animation is running.

# 16. RESPONSIVE BEHAVIOR

Support:
- Different Linux display resolutions.
- Fractional scaling.
- High-DPI displays.
- Different desktop environments.
- Window resizing.
- Light and dark themes.
- Keyboard-only navigation.

The floating bar must calculate its placement using available screen geometry rather than fixed absolute coordinates.

# 17. LINUX-NATIVE DESIGN REQUIREMENTS

The application must behave like a desktop product, not a website packaged as an application.

Requirements:
- Proper application window management.
- System tray integration, where supported.
- Global keyboard shortcuts.
- Always-on-top floating window.
- Desktop notifications.
- Microphone permissions.
- Accessibility support.
- Correct focus behavior.
- Multi-monitor awareness.
- Wayland/X11 compatibility where possible.

Do not assume all Linux desktop environments expose identical window-management or global-shortcut APIs.

Respect platform-specific limitations and implement graceful fallbacks.

# 18. ACCESSIBILITY

Implement:
- Keyboard navigation.
- Visible focus indicators.
- Screen-reader labels.
- Sufficient contrast.
- Accessible button sizes.
- Reduced-motion support.
- Clear recording status.
- Non-color-only state communication.

# 19. PERFORMANCE REQUIREMENTS

The UI must remain lightweight.

Avoid:
- Unnecessary background animations.
- Excessive component rerendering.
- Large unnecessary dependencies.
- Expensive shadows and blur.
- Excessive DOM or widget nesting.
- Continuous polling when event-driven updates are possible.

The floating bar should prioritize low latency and low resource usage.

# 20. DESIGN QUALITY CHECKLIST

Before declaring the UI complete, verify:

[ ] Consistent light theme.
[ ] Consistent dark theme.
[ ] Proper typography hierarchy.
[ ] Correct spacing scale.
[ ] Consistent corner radii.
[ ] Floating bar idle state.
[ ] Floating bar recording state.
[ ] Floating bar processing state.
[ ] Floating bar completion state.
[ ] Floating bar error state.
[ ] Actual audio-reactive waveform.
[ ] Smooth transitions.
[ ] Functional dashboard navigation.
[ ] Functional transcript history.
[ ] Functional search.
[ ] Functional settings.
[ ] Functional shortcut configuration.
[ ] Responsive layout.
[ ] High-DPI compatibility.
[ ] Keyboard accessibility.
[ ] No dead buttons.
[ ] No placeholder interactions.
[ ] No unnecessary visual clutter.

# 21. IMPLEMENTATION INSTRUCTIONS FOR CLAUDE CODE

Before modifying the existing application:

1. Inspect the entire repository.
2. Identify the existing framework and architecture.
3. Identify the current design system.
4. Inspect existing components and styles.
5. Identify functional components that must not be broken.
6. Map the existing application screens.
7. Prepare an implementation plan.

Then:

1. Establish centralized design tokens.
2. Build reusable UI components.
3. Implement the main application shell.
4. Implement the floating dictation bar independently.
5. Implement all recording states.
6. Implement dashboard and history.
7. Implement settings and onboarding.
8. Add transitions and micro-interactions.
9. Test on the actual Linux desktop environment.
10. Validate accessibility and performance.

IMPORTANT IMPLEMENTATION RULES:

- Preserve the existing backend and audio architecture.
- Do not rewrite working transcription functionality just to change the UI.
- Do not introduce unnecessary dependencies.
- Do not create fake functionality.
- Do not replace working components with static mockups.
- Do not make arbitrary architectural changes.
- Keep UI, state management and audio-processing responsibilities separated.
- Follow the repository's existing conventions.
- Verify every interaction before declaring completion.

# FINAL DESIGN DIRECTION

The finished product should combine:

Wispr Flow:
Floating voice-first experience.

Linear:
Beautiful minimal dashboard and consistent design system.

Raycast:
Keyboard-first desktop interactions.

Original product identity:
Linux-native functionality, multilingual Indian language support, efficient local processing and a distraction-free workflow.

The result must feel like a polished, production-quality Linux desktop application rather than a hackathon prototype.

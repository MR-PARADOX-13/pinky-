"""GTK4 CSS for Pinky Flow UI.

Visual direction: warm editorial utility. Color/type/layout tokens are
centralized here; the UI uses libadwaita widgets with small, explicit
overrides.
"""

STYLE_CSS = """
@define-color pinky_bg #f4f1ea;
@define-color pinky_surface #fffdf8;
@define-color pinky_ink #171311;
@define-color pinky_ink_2 #5f564d;
@define-color pinky_ink_3 #857b70;
@define-color pinky_line #ddd4c7;
@define-color pinky_accent #ff765e;
@define-color pinky_accent_hover #f2644b;
@define-color pinky_success #23864b;
@define-color pinky_warning #d99b42;
@define-color pinky_danger #e05252;

window.pinky-window {
    background: @pinky_bg;
    color: @pinky_ink;
}

.pinky-hero {
    background: transparent;
}

.pinky-hero-icon {
    margin-bottom: 4px;
}

.pinky-title {
    font-size: 2rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: @pinky_ink;
}

.pinky-state-label {
    font-size: 1rem;
    font-weight: 600;
    color: @pinky_ink_2;
}

.pinky-detail {
    font-size: 0.95rem;
    color: @pinky_ink_3;
}

.pinky-hero-video {
    border-radius: 18px;
    background: @pinky_surface;
    border: 1px solid @pinky_line;
    margin-top: 8px;
    min-height: 180px;
}

button.pinky-accent,
.pinky-toggle.pinky-accent {
    background: @pinky_accent;
    color: white;
    font-weight: 700;
    min-height: 44px;
    padding: 0 20px;
}

button.pinky-accent:hover,
.pinky-toggle.pinky-accent:hover {
    background: @pinky_accent_hover;
}

button.pinky-secondary {
    min-height: 40px;
}

.pinky-group {
    background: @pinky_surface;
    border-radius: 16px;
}

.pinky-preview-input {
    border-radius: 12px;
}

.pinky-preview-input textview,
.pinky-preview-input textview text {
    background: transparent;
}

.pinky-preview-output label {
    font-size: 0.98rem;
}

.pinky-preview-output {
    border-left: 3px solid @pinky_accent;
}

.pinky-transcript {
    padding: 14px 4px;
    color: @pinky_ink;
    font-size: 0.98rem;
}

window.pinky-state-recording .pinky-state-label { color: @pinky_accent; }
window.pinky-state-processing .pinky-state-label { color: @pinky_warning; }
window.pinky-state-complete .pinky-state-label { color: @pinky_success; }
window.pinky-state-idle .pinky-state-label { color: @pinky_ink_2; }
"""

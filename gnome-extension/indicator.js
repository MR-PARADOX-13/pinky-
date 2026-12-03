/* Pure logic for the Pinky Flow indicator: no St/Clutter/Shell imports, so
 * it runs under plain `gjs -m` in tests (tests/js/test_indicator.js).
 *
 * Service events: {type: 'state', value} | {type: 'delivered', ok, method}
 *                 | {type: 'error', message} | {type: 'timeout'}
 *                 | {type: 'connected'} | {type: 'disconnected'}
 * Visual states: see reduce() below.
 */

export const DEFAULTS = Object.freeze({
    size: 96,              // housing width, logical px
    position: 'bottom-center',
    margin: 32,            // logical px from the screen edge
    speed: 1.0,            // animation speed multiplier
    glow: 1.0,             // glow / halo intensity 0..1
    shadow: true,
    sensitivity: 1.0,      // mic level multiplier
    idle_visible: false,   // show the green "ready" button while idle
    success_ms: 2500,      // how long a result (and its message) stays
    error_ms: 3500,
    reduced_motion: 'system', // system | on | off (true/false accepted)
    show_fullscreen: false, // also draw over fullscreen apps
    theme: 'pinky-classic',
});

const POSITIONS = ['bottom-center', 'bottom-left', 'bottom-right', 'top-center', 'top-left', 'top-right',
    'center-left', 'center-right'];
// Single-word positions: "right"/"left" mean the middle of that screen edge.
const POSITION_ALIASES = {right: 'center-right', left: 'center-left', top: 'top-center', bottom: 'bottom-center'};
const THEMES = ['pinky-classic'];
const RANGES = {
    size: [48, 160], margin: [0, 200], speed: [0.25, 4], glow: [0, 1],
    sensitivity: [0.25, 4], success_ms: [200, 5000], error_ms: [1000, 15000],
};

/* camelCase keys are read as snake_case; unknown keys are reported and
 * ignored, bad values fall back to the default, numbers are clamped.
 * `corner` is the old indicator-position.json key. */
export function validateConfig(raw) {
    const config = {...DEFAULTS};
    const problems = [];
    if (!raw || typeof raw !== 'object' || Array.isArray(raw))
        return {config, problems: raw === undefined ? [] : ['config is not a JSON object']};
    raw = Object.fromEntries(Object.entries(raw).map(([k, v]) => [k.replace(/[A-Z]/g, c => `_${c.toLowerCase()}`), v]));
    if (typeof raw.corner === 'string' && raw.position === undefined)
        raw.position = raw.corner;
    delete raw.corner;
    if (typeof raw.position === 'string')
        raw.position = POSITION_ALIASES[raw.position] ?? raw.position;
    if (typeof raw.reduced_motion === 'boolean')
        raw.reduced_motion = raw.reduced_motion ? 'on' : 'off';
    for (const key of Object.keys(raw)) {
        if (!(key in DEFAULTS))
            problems.push(`${key}: unknown setting, ignored`);
    }
    for (const [key, [lo, hi]] of Object.entries(RANGES)) {
        if (raw[key] === undefined)
            continue;
        const n = Number(raw[key]);
        if (!Number.isFinite(n)) {
            problems.push(`${key}: not a number`);
            continue;
        }
        config[key] = Math.min(hi, Math.max(lo, n));
        if (config[key] !== n)
            problems.push(`${key}: clamped to ${config[key]}`);
    }
    for (const key of ['shadow', 'idle_visible', 'show_fullscreen']) {
        if (raw[key] === undefined)
            continue;
        if (typeof raw[key] === 'boolean')
            config[key] = raw[key];
        else
            problems.push(`${key}: expected true/false`);
    }
    const choose = (key, allowed) => {
        if (raw[key] === undefined)
            return;
        if (allowed.includes(raw[key]))
            config[key] = raw[key];
        else
            problems.push(`${key}: expected one of ${allowed.join(', ')}`);
    };
    choose('position', POSITIONS);
    choose('reduced_motion', ['system', 'on', 'off']);
    choose('theme', THEMES);
    return {config, problems};
}

/* Placement of a w x h box on a monitor rect. */
export function placement(position, monitor, w, h, margin) {
    const [vert, horiz] = position.split('-');
    const x = horiz === 'left' ? monitor.x + margin
        : horiz === 'right' ? monitor.x + monitor.width - w - margin
            : monitor.x + Math.round((monitor.width - w) / 2);
    const y = vert === 'top' ? monitor.y + margin
        : vert === 'bottom' ? monitor.y + monitor.height - h - margin
            : monitor.y + Math.round((monitor.height - h) / 2);
    return [x, y];
}

/* Bubble (bw x bh) above the button (or below it at the top edge), kept
 * fully on the monitor, e.g. for a small button flush with an edge. */
export function bubblePlacement(position, monitor, [hx, hy, hw, hh], bw, bh, gap) {
    const x = Math.min(Math.max(hx + Math.round((hw - bw) / 2), monitor.x), monitor.x + monitor.width - bw);
    const y = position.startsWith('top') ? hy + hh + gap : Math.max(monitor.y, hy - gap - bh);
    return [x, y];
}

/* Envelope follower: fast attack, slow release, per elapsed second, so the
 * result doesn't depend on how often levels arrive. Input/output 0..1. */
export class Envelope {
    constructor(attackPerSec = 18, releasePerSec = 3) {
        this.attack = attackPerSec;
        this.release = releasePerSec;
        this.value = 0;
    }

    update(level, dtSeconds) {
        const target = Math.min(1, Math.max(0, level));
        const rate = target > this.value ? this.attack : this.release;
        const k = 1 - Math.exp(-rate * Math.max(0, dtSeconds));
        this.value += (target - this.value) * k;
        return this.value;
    }

    reset() {
        this.value = 0;
    }
}

/* Visual states. `hidden` draws nothing at all; every other state shows the
 * button. Results (inserted..review) and notices (error, disconnected) are
 * held until a 'timeout' event, then settle.
 *
 *   hidden        idle with idle_visible off, service down, or extension idle
 *   ready         idle with idle_visible on (green, breathing)
 *   recording     listening: red, halo + waves follow the mic level
 *   processing    transcribing: orange, spinning arcs
 *   delivering    service state 'inserting': orange, fast arcs
 *   inserted      Delivered('inserted', true): green + sparkle
 *   command       Delivered('command', true): green + sparkle
 *   clipboard     Delivered('clipboard', true): green glow, "press Ctrl+V"
 *   review        Delivered('review', true): green, transcript + Copy
 *   error         Delivered(_, false) or Error while idle: slate ball
 *   disconnected  service vanished mid-dictation: slate ball, then hidden
 */
export const RESULTS = Object.freeze({inserted: 'inserted', command: 'command', clipboard: 'clipboard', review: 'review'});
const ACTIVE = ['recording', 'processing', 'delivering'];
export const HELD = ['inserted', 'command', 'clipboard', 'review', 'error', 'disconnected'];

/* Which ball artwork a visual state uses. */
export function ballFor(visual) {
    if (visual === 'recording')
        return 'recording';
    if (visual === 'processing' || visual === 'delivering')
        return 'processing';
    if (visual === 'error' || visual === 'disconnected')
        return 'error';
    return 'ready';
}

/* State machine. Green only after the service confirms delivery (Delivered);
 * results/notices are held until 'timeout' unless a new recording starts. */
export function reduce(current, event, idleVisible = false) {
    const resting = idleVisible ? 'ready' : 'hidden';
    switch (event.type) {
    case 'state':
        if (event.value === 'recording')
            return 'recording';
        if (event.value === 'processing')
            return 'processing';
        if (event.value === 'inserting')
            return 'delivering';
        if (event.value === 'idle')
            return HELD.includes(current) ? current : resting;
        return current;
    case 'delivered':
        // An unknown method name is never shown as success.
        return event.ok ? RESULTS[event.method] ?? 'error' : 'error';
    case 'error':
        // While still recording/processing (e.g. "mic disconnected - transcribing
        // what was recorded") the message is shown but the pipeline continues.
        return ACTIVE.includes(current) ? current : 'error';
    case 'timeout':
        if (current === 'disconnected')
            return 'hidden';
        return HELD.includes(current) ? resting : current;
    case 'connected':
        return current === 'hidden' || current === 'disconnected' ? resting : current;
    case 'disconnected':
        // Only worth a notice if the user was mid-dictation; otherwise vanish.
        return ACTIVE.includes(current) ? 'disconnected' : 'hidden';
    default:
        return current;
    }
}

/* Message for the bubble. Says how the text got there; null = no bubble. */
export function bubbleMessage(visual, mode, errorMessage = '') {
    switch (visual) {
    case 'inserted': return 'Typed into the app';
    case 'clipboard': return 'Copied — press Ctrl+V to paste';
    case 'review': return mode === 'review' ? null : 'Ready to review';
    case 'command': return 'Command done';
    case 'error': return errorMessage || 'Could not deliver the text';
    case 'disconnected': return 'Pinky Flow stopped';
    default: return null;
    }
}

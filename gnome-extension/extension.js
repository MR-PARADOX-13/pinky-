/* Pinky Flow recording indicator ("pinky-classic" button).
 *
 * Drawn as GNOME Shell chrome (not an app window), so it can never take
 * keyboard focus from the app being dictated into: everything stays
 * reactive: false / can_focus: false except the review-mode Copy button,
 * and nothing calls set_key_focus().
 *
 * Chrome wrappers: LayoutManager.addChrome({trackFullscreen: true}) OWNS the
 * tracked actor's `visible` - it sets it to true on add and again on every
 * overview/fullscreen change. So the tracked actors here are empty St.Bin
 * wrappers, and the extension only ever shows/hides their children. (Hiding
 * the tracked actor itself is what left two blank white boxes on screen.)
 *
 * Layers (pinky-classic/*.png, one shared transparent canvas, cut from the
 * reference GIF by scripts/indicator/build_assets.py):
 *   shadow, halo, 2x wave, housing, glow, arcs, sparkle, ball (one per state)
 * Every animation is a function of elapsed time (not frame count), the frame
 * clock runs only while something moves, and the recording pulse follows
 * the service's real microphone level (Level signal) through an envelope.
 * State logic, config validation and placement live in indicator.js and are
 * unit-tested under gjs.
 */

import St from 'gi://St';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {Envelope, ballFor, bubbleMessage, placement, reduce, validateConfig} from './indicator.js';

const BUS_NAME = 'io.github.pinky.Flow';
const OBJECT_PATH = '/io/github/pinky/Flow';
const IFACE = 'io.github.pinky.Flow';

// From pinky-classic/manifest.json (reference pixels).
const CANVAS = [460, 237];
const HOUSING = [128, 18, 222, 209]; // x, y, w, h
const BALL_CENTER = [229.3, 105.0];
const ARC_CENTER = [231, 110];

const BREATH_S = 2.4;
const SPIN_S = 1.2;
const DELIVER_SPIN_S = 0.5;
const WAVE_S = 1.1;
const BOUNCE_S = 0.45;
const SPARKLE_IN_S = 0.25;
const SPARKLE_HOLD_S = 1.0;
const SETTLE_S = 1.6;      // results stop animating (and the frame clock) after this
const FADE_MS = 160;
const BUBBLE_W = 260;

const CONFIG_DIR = GLib.build_filenamev([GLib.get_home_dir(), '.config', 'pinky']);

function readConfig() {
    // indicator.json; falls back to the older indicator-position.json ({"corner": ...}).
    for (const name of ['indicator.json', 'indicator-position.json']) {
        try {
            const [ok, bytes] = GLib.file_get_contents(GLib.build_filenamev([CONFIG_DIR, name]));
            if (!ok)
                continue;
            const {config, problems} = validateConfig(JSON.parse(new TextDecoder().decode(bytes)));
            for (const p of problems)
                console.warn(`Pinky Flow indicator: ${name}: ${p}`);
            return config;
        } catch (e) {
            if (!e.matches?.(GLib.FileError, GLib.FileError.NOENT))
                console.warn(`Pinky Flow indicator: ${name}: ${e.message}`);
        }
    }
    return validateConfig(undefined).config;
}

export default class PinkyFlowIndicatorExtension extends Extension {
    enable() {
        this._config = readConfig();
        this._mode = 'clipboard';
        this._lastTranscript = '';
        this._errorMessage = '';
        this._visual = 'hidden';
        this._level = 0;
        this._envelope = new Envelope();
        this._stateStart = 0;
        this._lastFrame = 0;
        this._settleId = null;
        this._signalIds = [];
        this._cancellable = new Gio.Cancellable();

        this._buildWidgets();
        this._position();
        this._connect(Main.layoutManager, 'monitors-changed', () => this._position());
        this._connect(St.ThemeContext.get_for_stage(global.stage), 'notify::scale-factor', () => this._rebuild());
        this._connectDBus();
    }

    disable() {
        this._cancellable.cancel();
        if (this._settleId) {
            GLib.source_remove(this._settleId);
            this._settleId = null;
        }
        for (const [obj, id] of this._signalIds)
            obj.disconnect(id);
        this._signalIds = [];
        this._proxy = null;
        this._destroyWidgets();
        this._cancellable = this._envelope = null;
    }

    _connect(obj, signal, handler) {
        this._signalIds.push([obj, obj.connect(signal, handler)]);
    }

    // ---- widgets -----------------------------------------------------

    _layer(name, pivot = BALL_CENTER) {
        const file = GLib.build_filenamev([this.path, 'pinky-classic', `${name}.png`]);
        const actor = new St.Widget({
            reactive: false, can_focus: false,
            width: this._w * this._sf, height: this._h * this._sf,
            // CSS px are scaled by the theme scale factor, so this is logical size.
            style: `background-image: url("file://${file}"); background-size: ${this._w}px ${this._h}px;`,
        });
        actor.set_pivot_point(pivot[0] / CANVAS[0], pivot[1] / CANVAS[1]);
        this._root.add_child(actor);
        return actor;
    }

    /* A fullscreen-tracked wrapper: the shell owns the wrapper's visibility,
     * the extension only shows/hides `child`. An St.Bin with a hidden child
     * has no size, so the wrapper draws and covers nothing. */
    _chrome(child) {
        const box = new St.Bin({child, reactive: false, can_focus: false});
        Main.layoutManager.addChrome(box, {trackFullscreen: true});
        return box;
    }

    _buildWidgets() {
        this._sf = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        const scale = this._config.size / HOUSING[2];
        this._w = Math.round(CANVAS[0] * scale);
        this._h = Math.round(CANVAS[1] * scale);
        this._root = new St.Widget({reactive: false, can_focus: false, visible: false, opacity: 0,
            width: this._w * this._sf, height: this._h * this._sf});
        this._layers = {
            shadow: this._layer('shadow'),
            halo: this._layer('halo-recording'),
            wave1: this._layer('wave-recording'),
            wave2: this._layer('wave-recording'),
            housing: this._layer('housing'),
            glow: this._layer('glow-ready'),
            arcs: this._layer('arcs-processing', ARC_CENTER),
            sparkle: this._layer('sparkle-success'),
        };
        this._balls = {};
        for (const s of ['ready', 'recording', 'processing', 'error']) {
            this._balls[s] = this._layer(`ball-${s}`);
            this._balls[s].opacity = 0;
        }
        this._layers.shadow.visible = this._config.shadow;
        this._rootBox = this._chrome(this._root); // reactive: false, so clicks pass through

        this._bubble = new St.BoxLayout({style_class: 'pinky-bubble', vertical: true, visible: false,
            reactive: false, can_focus: false, width: BUBBLE_W * this._sf});
        this._bubbleLabel = new St.Label({style_class: 'pinky-bubble-label'});
        this._bubbleLabel.clutter_text.set_line_wrap(true);
        this._bubble.add_child(this._bubbleLabel);
        this._copyButton = new St.Button({label: 'Copy', style_class: 'pinky-copy-button',
            can_focus: false, reactive: true, visible: false});
        this._copyButton.connect('clicked', () => {
            St.Clipboard.get_default().set_text(St.ClipboardType.CLIPBOARD, this._lastTranscript);
            this._bubbleLabel.set_text('Copied to clipboard');
            this._copyButton.visible = false;
        });
        this._bubble.add_child(this._copyButton);
        this._bubbleBox = this._chrome(this._bubble);

        this._timeline = new Clutter.Timeline({actor: this._root, duration: 1000, repeat_count: -1});
        this._timeline.connect('new-frame', () => this._frame());
    }

    _destroyWidgets() {
        this._timeline?.stop();
        this._rootBox?.destroy(); // destroying a tracked actor untracks it
        this._bubbleBox?.destroy();
        this._timeline = this._rootBox = this._bubbleBox = this._root = this._bubble = null;
        this._layers = this._balls = this._bubbleLabel = this._copyButton = null;
    }

    _rebuild() {
        const visual = this._visual;
        this._destroyWidgets();
        this._buildWidgets();
        this._position();
        this._visual = 'hidden';
        this._enter(visual);
    }

    _position() {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor || !this._rootBox)
            return;
        const s = this._w * this._sf / CANVAS[0];
        // Place by the housing box, not the canvas (which has room for the waves).
        const hw = Math.round(HOUSING[2] * s), hh = Math.round(HOUSING[3] * s);
        const [hx, hy] = placement(this._config.position, monitor, hw, hh, this._config.margin * this._sf);
        this._rootBox.set_position(hx - Math.round(HOUSING[0] * s), hy - Math.round(HOUSING[1] * s));
        const top = this._config.position.startsWith('top');
        const gap = 12 * this._sf;
        this._bubbleBox.set_position(hx + Math.round((hw - BUBBLE_W * this._sf) / 2),
            top ? hy + hh + gap : hy - gap - 70 * this._sf);
    }

    // ---- service -----------------------------------------------------

    _connectDBus() {
        // Async and cancellable: never blocks the compositor, never fires after
        // disable(), and never D-Bus-activates the service just to draw a button.
        Gio.DBusProxy.new_for_bus(Gio.BusType.SESSION,
            Gio.DBusProxyFlags.DO_NOT_AUTO_START | Gio.DBusProxyFlags.DO_NOT_LOAD_PROPERTIES,
            null, BUS_NAME, OBJECT_PATH, IFACE, this._cancellable, (_o, res) => {
                try {
                    this._proxy = Gio.DBusProxy.new_for_bus_finish(res);
                } catch (e) {
                    if (!e.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                        console.error(`Pinky Flow indicator: no D-Bus proxy: ${e.message}`);
                    return;
                }
                this._connect(this._proxy, 'g-signal', (_p, _s, name, params) => this._onSignal(name, params.deep_unpack()));
                this._connect(this._proxy, 'notify::g-name-owner', () => this._onOwner());
                this._onOwner();
            });
    }

    _onOwner() {
        if (!this._proxy.g_name_owner) {
            this._event({type: 'disconnected'});
            return;
        }
        this._event({type: 'connected'});
        // Pick up mode and an in-progress state (e.g. enabled mid-recording).
        this._proxy.call('org.freedesktop.DBus.Properties.GetAll', new GLib.Variant('(s)', [IFACE]),
            Gio.DBusCallFlags.NO_AUTO_START, 2000, this._cancellable, (proxy, res) => {
                try {
                    const props = proxy.call_finish(res).recursiveUnpack()[0];
                    this._mode = props.Mode ?? this._mode;
                    if (props.State)
                        this._event({type: 'state', value: props.State});
                } catch (e) {
                    // cancelled, or the service went away again: the signals still tell us
                }
            });
    }

    _onSignal(name, args) {
        if (name === 'StateChanged')
            this._event({type: 'state', value: args[1]});
        else if (name === 'Level')
            this._level = Math.min(1, args[0] * this._config.sensitivity);
        else if (name === 'TranscriptReady')
            this._lastTranscript = args[0];
        else if (name === 'Delivered')
            this._event({type: 'delivered', method: args[0], ok: args[1]});
        else if (name === 'Error')
            this._event({type: 'error', message: args[0]});
        else if (name === 'ModeChanged')
            this._mode = args[0];
    }

    // ---- state -------------------------------------------------------

    _event(event) {
        if (!this._root)
            return;
        if (event.type === 'error')
            this._errorMessage = event.message;
        else if (event.type === 'delivered' || (event.type === 'state' && event.value === 'recording'))
            this._errorMessage = ''; // a failed delivery says so, not an older error
        const next = reduce(this._visual, event, this._config.idle_visible);
        if (event.type === 'error' && next === this._visual)
            this._showBubble(event.message, false); // non-fatal: shown, pipeline continues
        // A repeated result (two transcripts in a row) restarts its animation and hold.
        if (next !== this._visual || event.type === 'delivered')
            this._enter(next);
    }

    _enter(visual) {
        const prev = this._visual;
        this._visual = visual;
        this._stateStart = GLib.get_monotonic_time() / 1e6;
        if (this._settleId) {
            GLib.source_remove(this._settleId);
            this._settleId = null;
        }
        const hold = this._holdMs(visual);
        if (hold) {
            this._settleId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, hold, () => {
                this._settleId = null;
                this._event({type: 'timeout'});
                return GLib.SOURCE_REMOVE;
            });
        }
        if (visual === 'recording' && prev !== 'recording') {
            this._envelope.reset();
            this._level = 0;
        }

        // Bubble: results and notices say what happened; listening clears it;
        // processing keeps any non-fatal message already showing.
        if (visual === 'hidden' || visual === 'ready' || visual === 'recording')
            this._showBubble(null, false);
        else if (prev !== visual || hold)
            this._updateResultBubble(visual);

        const fade = this._reducedMotion() ? 0 : FADE_MS;
        for (const [name, ball] of Object.entries(this._balls))
            ball.ease({opacity: name === ballFor(visual) ? 255 : 0, duration: fade, mode: Clutter.AnimationMode.EASE_OUT_QUAD});

        if (visual === 'hidden') {
            this._root.ease({opacity: 0, duration: fade, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                onStopped: finished => {
                    if (finished && this._visual === 'hidden' && this._root) {
                        this._root.visible = false;
                        this._timeline.stop();
                    }
                }});
            return;
        }
        this._root.visible = true;
        this._root.ease({opacity: 255, duration: fade,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        this._lastFrame = 0;
        if (!this._timeline.is_playing())
            this._timeline.start();
        this._frame();
    }

    _holdMs(visual) {
        switch (visual) {
        case 'inserted': case 'command': case 'clipboard':
            return this._config.success_ms;
        case 'review':
            return this._mode === 'review' ? 8000 : 2500;
        case 'error': case 'disconnected':
            return this._config.error_ms;
        default:
            return 0;
        }
    }

    _updateResultBubble(visual) {
        if (visual === 'processing' || visual === 'delivering')
            return;
        if (visual === 'review' && this._mode === 'review')
            this._showBubble(this._lastTranscript, true);
        else
            this._showBubble(bubbleMessage(visual, this._mode, this._errorMessage), false);
    }

    _showBubble(text, withCopy) {
        if (!text) {
            this._bubble.visible = false;
            return;
        }
        this._bubbleLabel.set_text(text);
        this._copyButton.visible = withCopy;
        this._bubble.visible = true;
    }

    _reducedMotion() {
        const rm = this._config.reduced_motion;
        return rm === 'on' || (rm === 'system' && !St.Settings.get().enable_animations);
    }

    // ---- per-frame ---------------------------------------------------

    /* Sets every layer for the current time; stops the frame clock once the
     * picture is static, so a settled or idle indicator costs nothing. */
    _frame() {
        if (!this._layers)
            return;
        if (this._visual === 'hidden') { // fading out: leave the last picture as it was
            this._timeline.stop();
            return;
        }
        const now = GLib.get_monotonic_time() / 1e6;
        const dt = this._lastFrame ? now - this._lastFrame : 0;
        this._lastFrame = now;
        const t = (now - this._stateStart) * this._config.speed;
        const still = this._reducedMotion();
        const glow = this._config.glow;
        const L = this._layers;
        const ball = this._balls[ballFor(this._visual)];
        let moving = !still;

        L.halo.opacity = L.wave1.opacity = L.wave2.opacity = L.glow.opacity = L.arcs.opacity = L.sparkle.opacity = 0;
        for (const a of [L.wave1, L.wave2, L.glow, L.sparkle, ...Object.values(this._balls)])
            a.set_scale(1, 1);
        L.arcs.rotation_angle_z = 0;

        switch (this._visual) {
        case 'ready': {
            const b = still ? 0.5 : 0.5 - 0.5 * Math.cos(2 * Math.PI * t / BREATH_S);
            L.glow.opacity = 255 * glow * (0.25 + 0.5 * b);
            ball.set_scale(1 + 0.025 * b, 1 + 0.025 * b);
            break;
        }
        case 'recording': {
            const e = this._envelope.update(this._level, dt);
            this._level *= Math.exp(-dt * 4); // stale level decays if the signal stops
            L.halo.opacity = 255 * glow * (0.25 + 0.75 * e);
            moving = true; // the halo follows the voice even under reduced motion
            if (still)
                break;
            ball.set_scale(1 + 0.12 * e, 1 + 0.12 * e);
            [L.wave1, L.wave2].forEach((w, i) => {
                const p = ((t / WAVE_S) + i / 2) % 1;
                w.set_scale(0.8 + 0.35 * p, 0.8 + 0.35 * p);
                w.opacity = 255 * Math.min(1, e * 1.6) * Math.sin(Math.PI * p);
            });
            break;
        }
        case 'processing':
        case 'delivering':
            L.arcs.opacity = 230;
            if (!still) // positive = clockwise on screen; delivering spins faster
                L.arcs.rotation_angle_z = (360 * t / (this._visual === 'delivering' ? DELIVER_SPIN_S : SPIN_S)) % 360;
            break;
        case 'inserted':
        case 'command':
        case 'clipboard': {
            const p = Math.min(1, t / BOUNCE_S);
            const k = still ? 0 : Math.sin(Math.PI * p) * (1 - p * 0.5);
            ball.set_scale(1 + 0.12 * k, 1 + 0.12 * k);
            L.glow.opacity = 255 * glow * (still ? 0.9 : Math.max(0.35, 1 - 0.65 * Math.max(0, t - BOUNCE_S)));
            L.glow.set_scale(1 + 0.15 * k, 1 + 0.15 * k);
            if (this._visual !== 'clipboard') {
                // frame 5's dashes: pop out, hold, fade
                const a = still ? 1 : Math.min(1, t / SPARKLE_IN_S) * Math.min(1, Math.max(0, 1 - (t - SPARKLE_IN_S - SPARKLE_HOLD_S) / 0.35));
                const sc = still ? 1 : 0.85 + 0.15 * Math.min(1, t / SPARKLE_IN_S);
                L.sparkle.opacity = 255 * a;
                L.sparkle.set_scale(sc, sc);
            }
            moving = !still && t < SETTLE_S;
            break;
        }
        case 'review':
            L.glow.opacity = 255 * glow * 0.6;
            moving = false;
            break;
        default:
            // error / disconnected: static, so it can't be mistaken for recording
            moving = false;
        }
        if (!moving)
            this._timeline.stop();
    }
}

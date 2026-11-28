/* Pinky Flow recording indicator.
 *
 * A small claymorphic square + status dot, drawn as GNOME Shell chrome
 * (not an app window) so it can never take keyboard focus away from
 * whatever the user is dictating into - everything here stays
 * reactive: false / can_focus: false except the review-mode Copy
 * button, and nothing ever calls set_key_focus(). Clicking shell
 * chrome doesn't move a Wayland app window's keyboard focus anyway
 * (the shell is the compositor, not a competing client), but the
 * flags are kept as a second guard per the explicit requirement.
 *
 * State mapping onto the service's 4 controller states:
 *   recording          -> green dot, blinking
 *   processing/inserting -> orange dot, solid
 *   inserting -> idle (a completed delivery)  -> red dot + bubble, auto-hide
 *   idle (from cancel, no prior inserting)    -> hidden, no bubble
 */

import St from 'gi://St';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const BUS_NAME = 'io.github.pinky.Flow';
const OBJECT_PATH = '/io/github/pinky/Flow';
const IFACE = 'io.github.pinky.Flow';

const SIZE = 28;
const DOT_SIZE = 10;
const MARGIN = 18;
const BUBBLE_HIDE_MS = 3000;
const PULSE_HALF_MS = 500; // two halves -> ~1s full pulse cycle

// shortcut: a plain JSON file instead of a GSettings schema + prefs.js
// GTK dialog. Upgrade to real extension preferences if this ever needs
// a settings UI.
const POSITION_CONFIG_PATH = GLib.build_filenamev(
    [GLib.get_home_dir(), '.config', 'pinky', 'indicator-position.json']);

function readCorner() {
    try {
        const [ok, bytes] = GLib.file_get_contents(POSITION_CONFIG_PATH);
        if (ok) {
            const text = new TextDecoder('utf-8').decode(bytes);
            const data = JSON.parse(text);
            if (['bottom-right', 'bottom-left', 'top-right', 'top-left'].includes(data.corner))
                return data.corner;
        }
    } catch (e) {
        // missing/invalid file: use the default silently
    }
    return 'bottom-right';
}

export default class PinkyFlowIndicatorExtension extends Extension {
    enable() {
        this._mode = 'clipboard';
        this._lastTranscript = '';
        this._pulsing = false;
        this._hideTimeoutId = null;

        this._buildWidgets();
        this._positionWidgets();
        this._connectDBus();
        this._connectThemeWatch();
    }

    disable() {
        this._stopPulse();
        if (this._hideTimeoutId) {
            GLib.source_remove(this._hideTimeoutId);
            this._hideTimeoutId = null;
        }
        if (this._proxySignalId) {
            this._proxy.disconnect(this._proxySignalId);
            this._proxySignalId = null;
        }
        this._proxy = null;

        if (this._interfaceSettings && this._colorSchemeId) {
            this._interfaceSettings.disconnect(this._colorSchemeId);
            this._interfaceSettings = null;
        }

        this._indicator?.destroy();
        this._indicator = null;
        this._dot = null;
        this._bubble = null;
        this._bubbleLabel = null;
        this._copyButton = null;
    }

    _buildWidgets() {
        this._indicator = new St.Widget({
            style_class: 'pinky-indicator',
            reactive: false,
            can_focus: false,
            width: SIZE,
            height: SIZE,
            visible: false,
        });

        this._dot = new St.Widget({
            style_class: 'pinky-dot',
            reactive: false,
            can_focus: false,
            width: DOT_SIZE,
            height: DOT_SIZE,
            x: (SIZE - DOT_SIZE) / 2,
            y: (SIZE - DOT_SIZE) / 2,
        });
        this._indicator.add_child(this._dot);

        this._bubble = new St.BoxLayout({
            style_class: 'pinky-bubble',
            vertical: true,
            visible: false,
            reactive: false,
            can_focus: false,
        });
        this._bubbleLabel = new St.Label({style_class: 'pinky-bubble-label'});
        this._bubbleLabel.clutter_text.set_line_wrap(true);
        this._bubble.add_child(this._bubbleLabel);

        this._copyButton = new St.Button({
            label: 'Copy',
            style_class: 'pinky-copy-button',
            can_focus: false,
            reactive: true,
            visible: false,
        });
        this._copyButton.connect('clicked', () => {
            St.Clipboard.get_default().set_text(
                St.ClipboardType.CLIPBOARD, this._lastTranscript);
            this._bubbleLabel.set_text('Copied to clipboard');
            this._copyButton.visible = false;
        });
        this._bubble.add_child(this._copyButton);

        Main.layoutManager.addChrome(this._indicator, {trackFullscreen: true});
        Main.layoutManager.addChrome(this._bubble, {trackFullscreen: true});
    }

    _positionWidgets() {
        const corner = readCorner();
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;

        const indicatorX = corner.endsWith('right')
            ? monitor.x + monitor.width - SIZE - MARGIN
            : monitor.x + MARGIN;
        const indicatorY = corner.startsWith('bottom')
            ? monitor.y + monitor.height - SIZE - MARGIN
            : monitor.y + MARGIN;
        this._indicator.set_position(indicatorX, indicatorY);

        // Bubble sits just above/below the square depending on corner,
        // same side of the screen.
        const bubbleWidth = 260;
        const bubbleX = corner.endsWith('right')
            ? monitor.x + monitor.width - bubbleWidth - MARGIN
            : monitor.x + MARGIN;
        const bubbleY = corner.startsWith('bottom')
            ? monitor.y + monitor.height - SIZE - MARGIN - 70
            : monitor.y + MARGIN + SIZE + 10;
        this._bubble.set_position(bubbleX, bubbleY);
        this._bubble.set_width(bubbleWidth);
    }

    _connectThemeWatch() {
        this._interfaceSettings = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._applyThemeShadow();
        this._colorSchemeId = this._interfaceSettings.connect(
            'changed::color-scheme', () => this._applyThemeShadow());
    }

    _applyThemeShadow() {
        const dark = this._interfaceSettings.get_string('color-scheme') === 'prefer-dark';
        this._indicator.set_style_class_name(
            dark ? 'pinky-indicator pinky-dark-shadow' : 'pinky-indicator');
    }

    _connectDBus() {
        try {
            this._proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, null,
                BUS_NAME, OBJECT_PATH, IFACE, null);
        } catch (e) {
            logError(e, 'Pinky Flow indicator: could not create D-Bus proxy');
            return;
        }

        this._fetchMode();

        this._proxySignalId = this._proxy.connect('g-signal', (proxy, sender, signalName, params) => {
            const args = params.deep_unpack();
            if (signalName === 'StateChanged')
                this._onStateChanged(args[0], args[1]);
            else if (signalName === 'TranscriptReady')
                this._lastTranscript = args[0];
            else if (signalName === 'ModeChanged')
                this._mode = args[0];
        });
    }

    _fetchMode() {
        try {
            const result = this._proxy.get_connection().call_sync(
                BUS_NAME, OBJECT_PATH, 'org.freedesktop.DBus.Properties', 'Get',
                new GLib.Variant('(ss)', [IFACE, 'Mode']),
                null, Gio.DBusCallFlags.NONE, -1, null);
            this._mode = result.deep_unpack()[0];
        } catch (e) {
            // Service may not be running yet - default stands until
            // the next ModeChanged signal or extension re-enable.
        }
    }

    _onStateChanged(oldState, newState) {
        if (newState === 'recording') {
            this._showDot('pinky-dot-recording', true);
        } else if (newState === 'processing' || newState === 'inserting') {
            this._showDot('pinky-dot-processing', false);
        } else if (newState === 'idle' && oldState === 'inserting') {
            this._showCompleted();
        } else if (newState === 'idle') {
            this._hideAll();
        }
    }

    _showDot(colorClass, pulsing) {
        this._bubble.visible = false;
        this._indicator.visible = true;
        this._dot.set_style_class_name(`pinky-dot ${colorClass}`);
        if (pulsing)
            this._startPulse();
        else
            this._stopPulse();
    }

    _showCompleted() {
        this._dot.set_style_class_name('pinky-dot pinky-dot-completed');
        this._stopPulse();
        this._indicator.visible = true;

        const reviewing = this._mode === 'review';
        this._bubbleLabel.set_text(reviewing ? this._lastTranscript : 'Text copied to clipboard');
        this._copyButton.visible = reviewing;
        this._bubble.visible = true;

        if (this._hideTimeoutId)
            GLib.source_remove(this._hideTimeoutId);
        this._hideTimeoutId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, BUBBLE_HIDE_MS, () => {
            this._hideAll();
            this._hideTimeoutId = null;
            return GLib.SOURCE_REMOVE;
        });
    }

    _hideAll() {
        this._indicator.visible = false;
        this._bubble.visible = false;
        this._stopPulse();
    }

    _startPulse() {
        if (this._pulsing)
            return;
        this._pulsing = true;

        const pulse = () => {
            if (!this._pulsing)
                return;
            this._dot.ease({
                opacity: 90,
                duration: PULSE_HALF_MS,
                mode: Clutter.AnimationMode.EASE_IN_OUT_SINE,
                onComplete: () => {
                    if (!this._pulsing)
                        return;
                    this._dot.ease({
                        opacity: 255,
                        duration: PULSE_HALF_MS,
                        mode: Clutter.AnimationMode.EASE_IN_OUT_SINE,
                        onComplete: pulse,
                    });
                },
            });
        };
        pulse();
    }

    _stopPulse() {
        this._pulsing = false;
        this._dot?.remove_all_transitions();
        if (this._dot)
            this._dot.opacity = 255;
    }
}

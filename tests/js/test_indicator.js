// Run: gjs -m tests/js/test_indicator.js   (also run by tests/test_indicator_js.py)
import {DEFAULTS, Envelope, HELD, ballFor, bubbleMessage, bubblePlacement, placement, reduce, validateConfig} from '../../gnome-extension/indicator.js';

let failures = 0;
function check(name, cond) {
    if (!cond) {
        failures++;
        print(`FAIL ${name}`);
    }
}

// config
check('defaults when missing', validateConfig(undefined).config.size === DEFAULTS.size);
let {config, problems} = validateConfig({size: 9999, glow: 'x', position: 'middle', idle_visible: 'yes', speed: 2});
check('clamps size', config.size === 160);
check('bad number ignored', config.glow === DEFAULTS.glow);
check('bad position ignored', config.position === 'bottom-center');
check('bool type checked', config.idle_visible === false);
check('valid kept', config.speed === 2);
check('problems reported', problems.length === 4);
check('legacy corner key', validateConfig({corner: 'top-right'}).config.position === 'top-right');
check('non-object', validateConfig('[]').problems.length === 1);
check('array is not an object', validateConfig([1]).problems.length === 1);
// the user's file, verbatim: camelCase, bare "right", boolean reducedMotion
({config, problems} = validateConfig({size: 48, margin: 0, position: 'right', glow: 0.98, speed: 1,
    showFullscreen: true, reducedMotion: false}));
check('user file: no problems', problems.length === 0);
check('right = middle of right edge', config.position === 'center-right');
check('showFullscreen read', config.show_fullscreen === true);
check('reducedMotion false = off', config.reduced_motion === 'off');
check('size/margin/glow kept', config.size === 48 && config.margin === 0 && config.glow === 0.98);
check('unknown key reported', validateConfig({colour: 'red'}).problems[0].includes('unknown'));
check('show_fullscreen default off', DEFAULTS.show_fullscreen === false);

// placement
const mon = {x: 100, y: 0, width: 1000, height: 800};
const [x, y] = placement('bottom-center', mon, 200, 100, 32);
check('bottom-center x', x === 500);
check('bottom-center y', y === 668);
check('top-left', placement('top-left', mon, 10, 10, 5).join() === '105,5');
check('center-right', placement('center-right', mon, 48, 40, 0).join() === '1052,380');
// bubble stays on screen when the button is flush with the right edge
const [bx, by] = bubblePlacement('center-right', mon, [1052, 380, 48, 40], 260, 70, 12);
check('bubble clamped inside', bx === 100 + 1000 - 260 && by === 380 - 12 - 70);
check('bubble below at top', bubblePlacement('top-center', mon, [500, 5, 48, 40], 260, 70, 12)[1] === 57);
check('bubble never above the monitor', bubblePlacement('bottom-center', mon, [500, 10, 48, 40], 260, 70, 12)[1] === 0);

// envelope: time-based, attack faster than release
const e = new Envelope();
e.update(1, 0.1);
const afterAttack = e.value;
check('attack rises quickly', afterAttack > 0.8);
e.update(0, 0.1);
check('release falls slowly', e.value > 0.5 && e.value < afterAttack);
const a = new Envelope(), b = new Envelope();
a.update(1, 0.2);
b.update(1, 0.1); b.update(1, 0.1);
check('rate independent of update frequency', Math.abs(a.value - b.value) < 1e-9);
check('clamped input', new Envelope().update(5, 10) <= 1);
// 15 Hz level steps rendered at 60 fps: no single frame jumps (smooth), but it still tracks
const env = new Envelope();
let prev = 0, maxStep = 0;
for (let f = 0; f < 120; f++) {
    const level = Math.floor(f / 4) % 2 ? 0.9 : 0.1; // a new Level value every 4th frame
    const val = env.update(level, 1 / 60);
    maxStep = Math.max(maxStep, Math.abs(val - prev));
    prev = val;
}
check('no abrupt amplitude jumps', maxStep < 0.3);
check('follows loud input', env.value > 0.2);
check('reset to silence', (env.reset(), env.value === 0));

// state machine
const s = (cur, ev, idle = false) => reduce(cur, ev, idle);
const st = value => ({type: 'state', value});
const ok = method => ({type: 'delivered', ok: true, method});
check('record', s('hidden', st('recording')) === 'recording');
check('processing', s('recording', st('processing')) === 'processing');
check('inserting is delivering', s('processing', st('inserting')) === 'delivering');
check('no success before delivery', s('delivering', st('idle')) === 'hidden');
check('no success before delivery (idle visible)', s('delivering', st('idle'), true) === 'ready');
check('inserted only on Delivered(inserted)', s('delivering', ok('inserted')) === 'inserted');
check('clipboard fallback', s('delivering', ok('clipboard')) === 'clipboard');
check('review', s('processing', ok('review')) === 'review');
check('command', s('processing', ok('command')) === 'command');
check('failed delivery is error', s('delivering', {type: 'delivered', ok: false, method: 'failed'}) === 'error');
check('unknown method is never success', s('delivering', ok('teleported')) === 'error');
check('ok=false never success', s('delivering', {type: 'delivered', ok: false, method: 'inserted'}) === 'error');
for (const held of HELD) {
    check(`${held} held through idle`, s(held, st('idle')) === held);
    check(`new recording overrides ${held}`, s(held, st('recording')) === 'recording');
}
check('result settles hidden', s('inserted', {type: 'timeout'}) === 'hidden');
check('result settles to ready', s('clipboard', {type: 'timeout'}, true) === 'ready');
check('timeout ignored when not held', s('recording', {type: 'timeout'}) === 'recording');
check('cancel goes idle', s('recording', st('idle'), true) === 'ready');
check('error while idle', s('hidden', {type: 'error', message: 'x'}) === 'error');
check('non-fatal error keeps recording', s('recording', {type: 'error', message: 'mic'}) === 'recording');
check('non-fatal error keeps delivering', s('delivering', {type: 'error', message: 'x'}) === 'delivering');
check('unknown service state ignored', s('processing', st('warming-up')) === 'processing');

// backend unavailability
check('down while idle draws nothing', s('hidden', {type: 'disconnected'}) === 'hidden');
check('down while ready hides', s('ready', {type: 'disconnected'}, true) === 'hidden');
check('down mid-recording notices', s('recording', {type: 'disconnected'}) === 'disconnected');
check('down mid-delivery notices', s('delivering', {type: 'disconnected'}) === 'disconnected');
check('disconnected settles hidden even if idle visible', s('disconnected', {type: 'timeout'}, true) === 'hidden');
check('reconnect shows ready', s('hidden', {type: 'connected'}, true) === 'ready');
check('reconnect stays hidden', s('disconnected', {type: 'connected'}) === 'hidden');
check('connected does not interrupt recording', s('recording', {type: 'connected'}) === 'recording');
check('down during result hides', s('inserted', {type: 'disconnected'}) === 'hidden');

// a whole crash-and-restart sequence, idle_visible off: nothing left floating
let v = 'hidden';
for (const ev of [{type: 'connected'}, st('recording'), {type: 'disconnected'}, {type: 'timeout'},
    {type: 'connected'}, st('idle')])
    v = reduce(v, ev, false);
check('crash/restart ends hidden', v === 'hidden');

// rapid toggles never end on a stale state
v = 'hidden';
for (let i = 0; i < 50; i++)
    v = reduce(v, st(i % 2 ? 'idle' : 'recording'));
check('rapid toggles end idle', v === 'hidden');

// artwork per state (reference colours: red listen, orange work, green done)
check('listening is red', ballFor('recording') === 'recording');
check('processing is orange', ballFor('processing') === 'processing' && ballFor('delivering') === 'processing');
for (const r of ['ready', 'inserted', 'command', 'clipboard', 'review'])
    check(`${r} is green`, ballFor(r) === 'ready');
check('error/disconnected slate', ballFor('error') === 'error' && ballFor('disconnected') === 'error');

// messages distinguish insertion from clipboard fallback
check('inserted msg', bubbleMessage('inserted') !== bubbleMessage('clipboard'));
check('clipboard says ctrl+v', bubbleMessage('clipboard').includes('Ctrl+V'));
check('error message passed through', bubbleMessage('error', 'insert', 'No microphone') === 'No microphone');
check('error default', bubbleMessage('error').length > 0);
check('review mode shows transcript instead', bubbleMessage('review', 'review') === null);
check('no bubble while listening', bubbleMessage('recording') === null && bubbleMessage('hidden') === null);
check('disconnected says so', /stopped/.test(bubbleMessage('disconnected')));

if (failures)
    imports.system.exit(1);
print('ok');

"""Build the Pinky Flow indicator layers from the reference GIF frames.

Source of truth: assets/animation/reference/voice-button-states.gif, whose 9
frames (row-major: red 0-2, green 3-5, orange 6-8) are extracted losslessly
to assets/animation/reference/frames/ by:

    convert assets/animation/reference/voice-button-states.gif -coalesce +adjoin \
        PNG32:assets/animation/reference/frames/frame-%d.png

Run (dev-time only; numpy + opencv-python, both in the `assistant` extra):

    .venv/bin/python scripts/indicator/build_assets.py

Writes assets/animation/pinky-classic/*.png + manifest.json. Every layer
shares one transparent canvas so the extension stacks them at (0, 0).

Reused pixels (unchanged from the reference): the housing and every ball are
cut from frames 3 (green), 0 (red), 6 (orange), the success dashes from
frame 5; only their paper background is removed and the ball under the
housing is inpainted. Generated layers
(green glow, red halo + sound waves, orange arcs, error ball) use colours and
geometry measured from frames 2, 4 and 8.
"""

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
FRAMES = ROOT / "assets" / "animation" / "reference" / "frames"
OUT = ROOT / "assets" / "animation" / "pinky-classic"

# Canvas (in reference pixels): wide enough for the red waves (x 148..574).
X0, Y0, W, H = 130, 0, 460, 237
PAPER = np.array([239, 233, 230], float)  # median paper colour, frame 3 corner
SS = 4  # supersampling for generated layers

# Measured from the frames.
ARC_CENTER = (361 - X0, 110 - Y0)
ARC_RADIUS = 72
ARC_STROKE = 10
ARC_COLOR = (252, 181, 112)
ARC_GAPS = [(33, 45), (171, 180), (219, 225), (309, 315)]  # degrees, clockwise from +x
WAVE_COLOR = (251, 109, 115)
GLOW_COLOR = (110, 225, 105)
HALO_COLOR = (246, 120, 128)


def load(i: int) -> np.ndarray:
    rgb = cv2.cvtColor(cv2.imread(str(FRAMES / f"frame-{i}.png")), cv2.COLOR_BGR2RGB)
    return rgb[Y0:Y0 + H, X0:X0 + W].astype(np.float32)


def luminance(rgb):
    return rgb @ np.array([0.299, 0.587, 0.114], np.float32)


def housing_mask(rgb) -> np.ndarray:
    """Everything inside the housing's outer black outline (holes filled)."""
    dark = (luminance(rgb) < 110).astype(np.uint8)
    barrier = cv2.dilate(dark, np.ones((3, 3), np.uint8))
    flood = barrier.copy() * 255
    pad = np.zeros((H + 2, W + 2), np.uint8)
    cv2.floodFill(flood, pad, (0, 0), 128)
    outside = flood == 128
    # The dilated barrier leaves a 1-2 px band of paper inside the outline's
    # outer edge; hand light pixels touching the outside back to the outside.
    light = luminance(rgb) > 170
    for _ in range(3):
        outside |= cv2.dilate(outside.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & light
    inside = (~outside).astype(np.uint8)
    # keep the largest component (the housing), drop specks
    n, labels, stats, _ = cv2.connectedComponentsWithStats(inside)
    biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (labels == biggest).astype(np.uint8)


def ball_geometry(rgb):
    """Ellipse of the coloured ball incl. its black outline: (cx, cy, rx, ry)."""
    sat = (rgb.max(-1) - rgb.min(-1)) > 90
    yy, xx = np.mgrid[:H, :W]
    sat &= np.hypot(xx - (360 - X0), yy - (105 - Y0)) < 55  # ignore halo/arcs
    sat = cv2.morphologyEx(sat.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(sat, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    (cx, cy), (w, h), _angle = cv2.fitEllipse(max(contours, key=cv2.contourArea))
    # walk outward from the colour edge through the black outline
    lum = luminance(rgb)
    extra = []
    for theta in np.linspace(0, 2 * np.pi, 72, endpoint=False):
        r0 = 0.5 * (w + h) / 2
        for r in np.arange(r0 - 2, r0 + 12, 0.5):
            x, y = int(round(cx + r * np.cos(theta))), int(round(cy + r * np.sin(theta)))
            if lum[y, x] > 150:
                extra.append(r - r0)
                break
    outline = float(np.median(extra))
    return cx, cy, w / 2 + outline, h / 2 + outline


def ellipse_alpha(cx, cy, rx, ry, feather=0.8) -> np.ndarray:
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    edge_px = (1 - d) * min(rx, ry)  # ~pixels inside the edge
    return np.clip(edge_px / feather + 0.5, 0, 1)


def rgba(rgb, alpha) -> np.ndarray:
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 1) * 255]).round().astype(np.uint8)
    return out


def save(name: str, image: np.ndarray) -> None:
    cv2.imwrite(str(OUT / f"{name}.png"), cv2.cvtColor(image, cv2.COLOR_RGBA2BGRA),
                [cv2.IMWRITE_PNG_COMPRESSION, 9])


def shadow_layer(rgb, inside) -> np.ndarray:
    """Drop shadow as translucent warm-dark pixels: on the reference paper it
    composites back to the original; on other backgrounds it stays a shadow."""
    near = cv2.dilate(inside, np.ones((61, 61), np.uint8)).astype(bool) & ~inside.astype(bool)
    darkest = np.array([120, 104, 94], np.float32)  # shadow core sampled right of the housing
    a = ((PAPER - rgb) / (PAPER - darkest)).mean(-1)
    a = cv2.GaussianBlur(np.clip((a - 0.06) / 0.94, 0, 1), (0, 0), 1.2)  # drop paper-grain noise
    a[~near] = 0
    return rgba(np.broadcast_to(darkest, rgb.shape), a)


def housing_layer(rgb, inside, ball) -> np.ndarray:
    """Housing pixels as-is, ball area inpainted from the surrounding surface,
    outer anti-aliasing recovered from the outline's darkness against paper."""
    cx, cy, rx, ry = ball
    hole = (ellipse_alpha(cx, cy, rx + 3, ry + 3) > 0).astype(np.uint8)
    clean = cv2.inpaint(rgb.astype(np.uint8), hole, 9, cv2.INPAINT_TELEA).astype(np.float32)
    ring = cv2.dilate(inside, np.ones((5, 5), np.uint8)).astype(bool) & ~inside.astype(bool)
    edge_a = np.clip((PAPER.mean() - luminance(rgb)) / PAPER.mean(), 0, 1)
    alpha = inside.astype(np.float32)
    alpha[ring] = edge_a[ring]
    colour = np.where(ring[..., None], 0, clean)  # AA fringe is outline ink
    return rgba(colour, alpha)


def ball_layer(rgb, ball, target_center) -> np.ndarray:
    """The reference ball, moved by a whole-pixel offset so every state's ball
    sits on the same centre (no resampling of the artwork)."""
    cx, cy, rx, ry = ball
    a = ellipse_alpha(cx, cy, rx, ry)
    layer = rgba(rgb, a)
    dx, dy = int(round(target_center[0] - cx)), int(round(target_center[1] - cy))
    return np.roll(np.roll(layer, dy, axis=0), dx, axis=1)


def supersampled(draw) -> np.ndarray:
    """draw(canvas_float_alpha, scale) on a SS-times larger single-channel canvas."""
    big = np.zeros((H * SS, W * SS), np.float32)
    draw(big, SS)
    return cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)


def glow_layer(ball, colour, spread=14, strength=0.55) -> np.ndarray:
    cx, cy, rx, ry = ball
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) * (rx + ry) / 2 - (rx + ry) / 2
    a = strength * np.exp(-np.clip(d, 0, None) ** 2 / (2 * (spread / 2) ** 2))
    a[d < -2] = 0  # nothing under the ball
    return rgba(np.broadcast_to(np.array(colour, np.float32), (H, W, 3)), a)


def halo_layer(inside) -> np.ndarray:
    blurred = cv2.GaussianBlur(cv2.dilate(inside, np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), 16)
    a = np.clip(blurred * 1.15, 0, 1) * 0.45
    a = np.where(inside.astype(bool), a * 0.55, a)  # lighter tint over the housing
    return rgba(np.broadcast_to(np.array(HALO_COLOR, np.float32), (H, W, 3)), a)


def arcs_layer() -> np.ndarray:
    def draw(big, s):
        gaps = sorted(ARC_GAPS)
        starts = [g[1] for g in gaps]
        ends = [g[0] for g in gaps[1:]] + [gaps[0][0] + 360]
        for a0, a1 in zip(starts, ends):
            cv2.ellipse(big, (ARC_CENTER[0] * s, ARC_CENTER[1] * s), (ARC_RADIUS * s, ARC_RADIUS * s),
                        0, a0 + 3, a1 - 3, 1.0, ARC_STROKE * s, cv2.LINE_AA)
    a = cv2.GaussianBlur(supersampled(draw), (0, 0), 0.7) * 0.85
    return rgba(np.broadcast_to(np.array(ARC_COLOR, np.float32), (H, W, 3)), a)


def wave_layer(center) -> np.ndarray:
    """One '(' ')' pair like frame 2's, at the frame-1 radius; the extension
    scales/fades it outward (frame 1 -> frame 2 radius ratio ~1.27)."""
    cx, cy = center
    def draw(big, s):
        r = 165  # chosen so the pair reaches x~195/533 like frame 1
        for mid in (0, 180):
            cv2.ellipse(big, (int(cx * s), int(cy * s)), (r * s, int(r * 0.95 * s)), 0,
                        mid - 17, mid + 17, 1.0, 9 * s, cv2.LINE_AA)
    a = cv2.GaussianBlur(supersampled(draw), (0, 0), 1.0) * 0.9
    return rgba(np.broadcast_to(np.array(WAVE_COLOR, np.float32), (H, W, 3)), a)


def sparkle_layer(rgb, inside) -> np.ndarray:
    """Frame 5's four green dashes, reference pixels un-mixed from the paper:
    alpha is how far each pixel is from paper towards the dash colour."""
    far = ~cv2.dilate(inside, np.ones((15, 15), np.uint8)).astype(bool)
    green = (rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])) > 40
    core = green & far
    ink = np.median(rgb[core], axis=0)
    region = cv2.dilate(core.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & far
    step = ink - PAPER
    a = np.clip(((rgb - PAPER) @ step) / (step @ step), 0, 1)
    a[~region] = 0
    return rgba(np.broadcast_to(ink, rgb.shape), a)


def error_ball(ball_rgba) -> np.ndarray:
    """Same drawn ball, recoloured to a muted slate: clearly not red/orange/green."""
    rgb = ball_rgba[..., :3].astype(np.float32)
    lum = luminance(rgb)[..., None]
    slate = np.array([118, 128, 150], np.float32)
    out = np.clip(lum / 150.0 * slate, 0, 255)
    return np.dstack([out, ball_rgba[..., 3]]).astype(np.uint8)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = load(3)  # green key frame: cleanest housing (no glow, no arcs)
    inside = housing_mask(base)
    green = ball_geometry(base)
    target = (green[0], green[1])

    save("shadow", shadow_layer(base, inside))
    save("housing", housing_layer(base, inside, green))
    balls = {}
    for state, frame in (("ready", 3), ("recording", 0), ("processing", 6)):
        rgb = load(frame)
        balls[state] = ball_layer(rgb, ball_geometry(rgb), target)
        save(f"ball-{state}", balls[state])
    save("ball-error", error_ball(balls["recording"]))
    save("glow-ready", glow_layer(green, GLOW_COLOR))
    save("halo-recording", halo_layer(inside))
    save("wave-recording", wave_layer(target))
    save("arcs-processing", arcs_layer())
    save("sparkle-success", sparkle_layer(load(5), inside))

    ys, xs = np.nonzero(inside)
    manifest = {
        "source": "assets/animation/reference/voice-button-states.gif (frames 0, 3, 5, 6 reused; 2, 4, 8 measured)",
        "canvas": [W, H],
        "housing_box": [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)],
        "ball_center": [round(target[0], 1), round(target[1], 1)],
        "arc_center": list(ARC_CENTER),
        "frame_ms": 140,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()

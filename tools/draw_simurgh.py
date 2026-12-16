"""Original paper-cut style Simurgh avatar for a 240x240 round display.

Run:  pip install pillow  &&  python draw_simurgh.py
Writes simurgh_frames.h; copy it into firmware/simurgh/.

Style: layered cut-paper shapes with soft drop shadows, warm fire palette,
turquoise head. Wings raised in a V, tail curling around the round screen.
Moods: normal, blink, talk, happy, sad, surprised, think, sleep.
"""
import math
from PIL import Image, ImageDraw, ImageFilter

S = 4
W = 240 * S


def p(v):
    return v * S


BG = (34, 32, 40)
SHADOW = (0, 0, 0, 110)
RED = (196, 52, 40)
VERMILION = (232, 88, 44)
ORANGE = (246, 132, 52)
CORAL = (248, 160, 120)
PINK = (250, 196, 186)
GOLD = (252, 206, 72)
CREAM = (255, 238, 214)
TEAL = (38, 170, 168)
TEAL_DARK = (20, 112, 120)
MINT = (176, 236, 222)
PUPIL = (24, 22, 34)
WHITE = (255, 255, 255)
BEAK = (232, 168, 60)
BEAK_DARK = (176, 104, 34)
MOUTH = (120, 30, 40)
BLUSH = (255, 150, 150)


def feather_poly(cx, cy, length, width, ang, serrate=True, curve=0.0):
    """Points of a cut-paper feather from (cx,cy) toward angle ang (deg, 0=up).
    curve bends the feather sideways (fraction of length)."""
    a = math.radians(ang)
    ux, uy = math.sin(a), -math.cos(a)
    nx, ny = -uy, ux
    n = 60
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        w = width * (math.sin(math.pi * t) ** 0.8) * (0.3 + 0.7 * t)
        bend = curve * length * t * t
        bx = cx + ux * length * t + nx * bend
        by = cy + uy * length * t + ny * bend
        wl = w
        wr = w
        if serrate and 0.25 < t < 0.97:
            wr = w * (0.62 + 0.38 * ((i % 5) / 4))   # zigzag notches on one edge
        left.append((bx + nx * wl, by + ny * wl))
        right.append((bx - nx * wr, by - ny * wr))
    pts = left + right[::-1]
    return pts


def stripes(cx, cy, length, width, ang, color, curve=0.0, count=4):
    """Small leaf-shaped cut-outs along the feather's centre line."""
    a = math.radians(ang)
    ux, uy = math.sin(a), -math.cos(a)
    nx, ny = -uy, ux
    out = []
    for k in range(count):
        t = 0.35 + 0.5 * k / max(1, count - 1)
        bend = curve * length * t * t
        bx = cx + ux * length * t + nx * bend
        by = cy + uy * length * t + ny * bend
        L = length * 0.09
        w = width * 0.22
        out.append(([(bx - ux * L, by - uy * L), (bx + nx * w, by + ny * w),
                     (bx + ux * L, by + uy * L), (bx - nx * w, by - ny * w)], color))
    return out


class Paper:
    """Collects shapes, then draws each with a soft shadow underneath (cut-paper look)."""

    def __init__(self):
        self.img = Image.new("RGBA", (W, W), BG + (255,))

    def layer(self, shapes):
        # shapes: list of (kind, coords, color)
        sh = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        col = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        cd = ImageDraw.Draw(col)
        for kind, coords, color in shapes:
            sc = [(x + 2.2, y + 3.0) for x, y in coords] if kind == "poly" else \
                 [coords[0] + 2.2, coords[1] + 3.0, coords[2] + 2.2, coords[3] + 3.0]
            if kind == "poly":
                sd.polygon([(p(x), p(y)) for x, y in sc], fill=SHADOW)
                cd.polygon([(p(x), p(y)) for x, y in coords], fill=color)
            else:
                sd.ellipse([p(v) for v in sc], fill=SHADOW)
                cd.ellipse([p(v) for v in coords], fill=color)
        sh = sh.filter(ImageFilter.GaussianBlur(p(1.6)))
        self.img = Image.alpha_composite(self.img, sh)
        self.img = Image.alpha_composite(self.img, col)

    def detail(self, fn):
        d = ImageDraw.Draw(self.img)
        fn(d)


def feather(cx, cy, length, width, ang, color, stripe_col, curve=0.0, count=4):
    shapes = [("poly", feather_poly(cx, cy, length, width, ang, True, curve), color)]
    for pts, c in stripes(cx, cy, length, width, ang, stripe_col, curve, count):
        shapes.append(("poly", pts, c))
    return shapes


def draw(eyes="open", beak="closed"):
    pp = Paper()

    # --- Persian eight-point gold stars in the background ---
    def star8(cx, cy, r):
        pts = []
        for k in range(16):
            a = math.radians(k * 22.5)
            rr = r if k % 2 == 0 else r * 0.55
            pts.append((cx + math.sin(a) * rr, cy - math.cos(a) * rr))
        return pts
    pp.layer([("poly", star8(x, y, r), GOLD) for x, y, r in
              [(66, 34, 5), (176, 30, 4), (28, 160, 4), (212, 164, 5), (196, 206, 3), (44, 204, 3)]])

    # --- tail: feathers curling around the bottom of the round screen ---
    tail = []
    cols = [RED, VERMILION, ORANGE, CORAL, PINK, CORAL, ORANGE, VERMILION, RED]
    for i, c in enumerate(cols):
        t = i / (len(cols) - 1)
        ang = -128 + t * 256                     # spread from lower-left to lower-right
        tail += feather(120, 150, 88, 17, 180 + ang * 0.55, c, GOLD if c in (RED, VERMILION) else CREAM,
                        curve=0.18 if ang < 0 else -0.18, count=4)
    pp.layer(tail)

    # --- wings raised in a V ---
    for side in (-1, 1):
        wing = []
        sx, sy = 120 + side * 18, 132
        specs = [(-82, 84, RED, GOLD), (-68, 94, VERMILION, GOLD), (-54, 100, ORANGE, CREAM),
                 (-40, 98, CORAL, CREAM), (-27, 90, PINK, GOLD), (-15, 78, ORANGE, CREAM)]
        for ang, ln, c, sc in specs:
            wing += feather(sx, sy, ln, 15, ang if side < 0 else -ang, c, sc,
                            curve=0.14 if side < 0 else -0.14, count=4)
        pp.layer(wing)

    # --- body: chest with layered scale feathers ---
    body = [("ellipse", [96, 128, 144, 196], CORAL)]
    for row, (y, c) in enumerate([(150, PINK), (164, CREAM), (178, PINK)]):
        for k in range(-2, 3):
            x = 120 + k * 10 + (5 if row % 2 else 0)
            if abs(x - 120) < 22 - row * 2:
                body.append(("poly", [(x - 6, y - 4), (x + 6, y - 4), (x, y + 8)], c))
    pp.layer(body)

    # --- crest: three curling plumes ---
    crest = []
    crest += feather(120, 82, 46, 9, -26, TEAL, GOLD, curve=-0.35, count=3)
    crest += feather(120, 82, 46, 9, 26, TEAL, GOLD, curve=0.35, count=3)
    crest += feather(120, 82, 54, 10, 0, VERMILION, GOLD, curve=0.0, count=3)
    pp.layer(crest)

    # --- head: turquoise with a zigzag feather collar ---
    collar = []
    for k in range(11):
        a = math.radians(200 + k * 14)
        x, y = 120 + math.cos(a) * 34, 112 - math.sin(a) * 30
        collar.append(("poly", [(x - 6, y - 2), (x + 6, y - 2), (120 + math.cos(a) * 44, 112 - math.sin(a) * 40)], TEAL_DARK))
    pp.layer(collar + [("ellipse", [80, 76, 160, 150], TEAL)])
    pp.layer([("ellipse", [91, 94, 149, 148], MINT)])

    def face(d):
        lw = lambda v: int(p(v))
        # cheeks (bigger when happy)
        br = 8 if eyes == "happy" else 6
        for cx in (100, 140):
            d.ellipse([p(cx - br), p(132), p(cx + br), p(138 + (1 if br > 6 else 0))], fill=BLUSH)
        # eyes
        for cx in (106, 134):
            cy = 116
            side = -1 if cx < 120 else 1
            if eyes in ("open", "sad", "think", "surprised"):
                rx, ry = (11, 14) if eyes == "surprised" else (10, 12)
                d.ellipse([p(cx - rx), p(cy - ry), p(cx + rx), p(cy + ry)], fill=WHITE)
                ox, oy = {"sad": (0, 3), "think": (3, -4)}.get(eyes, (0, 0))
                if eyes == "surprised":
                    d.ellipse([p(cx - 5), p(cy - 4), p(cx + 5), p(cy + 6)], fill=PUPIL)
                    d.ellipse([p(cx - 3), p(cy - 3), p(cx), p(cy)], fill=WHITE)
                else:
                    d.ellipse([p(cx - 7 + ox), p(cy - 7 + oy), p(cx + 7 + ox), p(cy + 10 + oy)], fill=PUPIL)
                    d.ellipse([p(cx - 5 + ox), p(cy - 6 + oy), p(cx - 1 + ox), p(cy - 2 + oy)], fill=WHITE)
                    d.line([p(cx + side * 9), p(cy - 6), p(cx + side * 16), p(cy - 11)],
                           fill=PUPIL, width=lw(2.4))
            elif eyes == "happy":       # smiling eyes: upside-down U
                d.arc([p(cx - 10), p(cy - 6), p(cx + 10), p(cy + 10)], 200, 340, fill=PUPIL, width=lw(3.5))
            elif eyes == "sleep":       # relaxed, slightly lower closed lids
                d.arc([p(cx - 10), p(cy - 4), p(cx + 10), p(cy + 8)], 20, 160, fill=PUPIL, width=lw(3))
            else:                       # blink
                d.arc([p(cx - 10), p(cy - 7), p(cx + 10), p(cy + 7)], 20, 160, fill=PUPIL, width=lw(3))
        # eyebrows
        if eyes == "sad":
            d.line([p(96), p(104), p(115), p(98)], fill=PUPIL, width=lw(2.5))
            d.line([p(125), p(98), p(144), p(104)], fill=PUPIL, width=lw(2.5))
        elif eyes == "surprised":
            for cx in (106, 134):
                d.arc([p(cx - 10), p(92), p(cx + 10), p(104)], 200, 340, fill=PUPIL, width=lw(2.5))
        elif eyes == "think":
            d.line([p(97), p(101), p(115), p(101)], fill=PUPIL, width=lw(2.5))
            d.line([p(125), p(99), p(143), p(94)], fill=PUPIL, width=lw(2.5))
        # beak
        if beak == "closed":
            d.polygon([(p(113), p(128)), (p(127), p(128)), (p(120), p(142))], fill=BEAK)
            d.line([p(113), p(128), p(127), p(128)], fill=BEAK_DARK, width=lw(1.6))
        elif beak == "o":               # surprised: wide round mouth
            d.polygon([(p(111), p(125)), (p(129), p(125)), (p(120), p(133))], fill=BEAK)
            d.ellipse([p(112), p(130), p(128), p(148)], fill=MOUTH)
            d.polygon([(p(112), p(145)), (p(128), p(145)), (p(120), p(153))], fill=BEAK_DARK)
        else:                           # open (talk / happy)
            d.polygon([(p(112), p(126)), (p(128), p(126)), (p(120), p(135))], fill=BEAK)
            d.ellipse([p(114), p(132), p(126), p(144)], fill=MOUTH)
            d.polygon([(p(113), p(140)), (p(127), p(140)), (p(120), p(149))], fill=BEAK_DARK)
        # extras
        if eyes == "sad":               # a small tear
            d.polygon([(p(100), p(126)), (p(97), p(133)), (p(103), p(133))], fill=(120, 200, 255))
            d.ellipse([p(97), p(130), p(103), p(137)], fill=(120, 200, 255))
        if eyes == "think":             # thought dots
            for x, y, r in ((150, 92, 2), (157, 84, 3), (165, 75, 4)):
                d.ellipse([p(x - r), p(y - r), p(x + r), p(y + r)], fill=CREAM)
        if eyes == "sleep":             # Z z
            for x, y, sz in ((148, 84, 7), (160, 70, 5)):
                d.line([p(x), p(y), p(x + sz), p(y), p(x), p(y + sz), p(x + sz), p(y + sz)],
                       fill=CREAM, width=lw(2))
        # small gold jewel on the forehead
        d.ellipse([p(116), p(88), p(124), p(96)], fill=GOLD)

    pp.detail(face)

    img = pp.img.convert("RGB").resize((240, 240), Image.LANCZOS)
    mask = Image.new("L", (240, 240), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 239, 239], fill=255)
    out = Image.new("RGB", (240, 240), (0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def rgb565(img, box=None):
    """Turn an RGB image (or part of it) into a list of 16-bit RGB565 colours."""
    if box:
        img = img.crop(box)
    data = img.convert("RGB").tobytes()          # r, g, b, r, g, b, ...
    return [((data[i] >> 3) << 11) | ((data[i + 1] >> 2) << 5) | (data[i + 2] >> 3)
            for i in range(0, len(data), 3)]


def c_array(name, size, values):
    rows = [", ".join(f"0x{v:04X}" for v in values[i:i + 16]) for i in range(0, len(values), 16)]
    return f"const uint16_t {name}[{size}] = {{\n  " + ",\n  ".join(rows) + "\n};\n"


if __name__ == "__main__":
    # Draws every mood and writes firmware/simurgh/simurgh_frames.h:
    # one full 240x240 picture, plus only the face area for each mood (saves memory).
    FACE_X, FACE_Y, FACE_W, FACE_H = 70, 60, 104, 100
    moods = {"normal": ("open", "closed"), "blink": ("closed", "closed"), "talk": ("open", "open"),
             "happy": ("happy", "open"), "sad": ("sad", "closed"), "surprised": ("surprised", "o"),
             "think": ("think", "closed"), "sleep": ("sleep", "closed")}
    frames = {k: draw(e, b) for k, (e, b) in moods.items()}
    box = (FACE_X, FACE_Y, FACE_X + FACE_W, FACE_Y + FACE_H)

    out = ["// Simurgh frames: one full 240x240 background + face patches (RGB565)",
           "#pragma once", "#include <stdint.h>", "",
           f"#define FACE_X {FACE_X}", f"#define FACE_Y {FACE_Y}",
           f"#define FACE_W {FACE_W}", f"#define FACE_H {FACE_H}", "",
           c_array("simurgh_full", "240 * 240", rgb565(frames["normal"]))]
    for k, img in frames.items():
        out.append(c_array(f"face_{k}", "FACE_W * FACE_H", rgb565(img, box)))
    with open("simurgh_frames.h", "w") as f:
        f.write("\n".join(out))
    print("wrote simurgh_frames.h")

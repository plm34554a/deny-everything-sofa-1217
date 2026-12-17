#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Pure-stdlib editorial cartoon renderer. Draws a golden retriever sitting
proudly in the exploded fluff of a sofa cushion, whistling innocently,
insisting it was like that when he got here. Rendered at 2x and box
downsampled to a 1024x1024 PNG written to /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S

INK = (43, 32, 28)
WALL = (250, 238, 214)
WALL_SHADE = (240, 220, 188)
FLOOR = (198, 140, 94)
FLOOR_LINE = (164, 108, 66)
RUG = (176, 72, 62)
RUG_RING = (226, 176, 120)
TEAL = (40, 130, 130)
TEAL_DARK = (24, 94, 98)
TEAL_LIGHT = (76, 162, 156)
TEAL_PALE = (110, 186, 178)
GOLD = (233, 166, 74)
GOLD_DARK = (196, 122, 44)
GOLD_DEEP = (168, 98, 36)
CREAM = (252, 231, 192)
NOSE = (52, 37, 35)
FLUFF = (255, 253, 248)
FLUFF_SHADE = (224, 233, 241)
RED = (198, 54, 54)
TAG = (246, 198, 72)
PINK = (238, 150, 148)
WHITE = (255, 255, 255)
WOOD = (96, 62, 40)
GRAY = (128, 134, 140)


class Canvas:
    def __init__(self):
        self.fb = bytearray(W * H * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.fb[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, col):
        x, y, w, h = int(x * S), int(y * S), int(w * S), int(h * S)
        for yy in range(y, y + h):
            self.span(yy, x, x + w - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        if rot == 0.0:
            for yy in range(int(cy - ry), int(cy + ry) + 1):
                t = (yy - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self.span(yy, int(cx - dx), int(cx + dx), col)
            return
        a = math.radians(rot)
        c, s = math.cos(a), math.sin(a)
        ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        exty = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        A = c * c / (rx * rx) + s * s / (ry * ry)
        for yy in range(int(cy - exty), int(cy + exty) + 1):
            dy = yy - cy
            B = 2 * s * c * dy * (1 / (rx * rx) - 1 / (ry * ry))
            C = s * s * dy * dy / (rx * rx) + c * c * dy * dy / (ry * ry) - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            r = math.sqrt(disc)
            self.span(yy, int(cx + (-B - r) / (2 * A)),
                      int(cx + (-B + r) / (2 * A)), col)

    def ell_o(self, cx, cy, rx, ry, col, ow=5, rot=0.0):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, col, rot)

    def poly(self, pts, col):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(p)
            for i in range(n):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, int(xs[i]), int(xs[i + 1]), col)

    def poly_o(self, pts, col, ow=5):
        self.poly(pts, col)
        n = len(pts)
        for i in range(n):
            self.line(pts[i], pts[(i + 1) % n], ow, INK)

    def rrect(self, x, y, w, h, r, col):
        for yy in range(int(y * S), int((y + h) * S)):
            ly = yy / S - y
            inset = 0.0
            if ly < r:
                inset = r - math.sqrt(max(0.0, r * r - (r - ly) ** 2))
            elif ly > h - r:
                d = ly - (h - r)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            self.span(yy, int((x + inset) * S), int((x + w - inset) * S), col)

    def rrect_o(self, x, y, w, h, r, col, ow=5):
        self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rrect(x, y, w, h, r, col)

    def line(self, p1, p2, w, col):
        x1, y1 = p1
        x2, y2 = p2
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(2.0, w / 3)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                          w / 2, w / 2, col)

    def curve(self, pts, w, col):
        """Smooth polyline through points (quadratic-ish via many stamps)."""
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], w, col)

    def arc(self, cx, cy, r, a0, a1, w, col):
        steps = max(4, int(abs(a1 - a0) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev:
                self.line(prev, p, w, col)
            prev = p


# 5x7 bitmap font for the speech bubble
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'W': ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ' ': ["00000"] * 7,
}


def draw_text(cv, text, cx, y, scale, col):
    cw = 6 * scale
    x = cx - len(text) * cw / 2
    for ch in text:
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] == '1':
                    cv.rect(x + col_i * scale, y + row * scale,
                            scale + 1.6, scale + 1.6, col)
        x += cw


def puff(cv, cx, cy, r, outline=True):
    """One scalloped fluff puff: ink halo, white body, shaded belly."""
    squash = 0.78 + (int(r) % 5) * 0.05
    if outline:
        cv.ellipse(cx, cy, r + 4, r * squash + 4, INK)
    cv.ellipse(cx, cy, r, r * squash, FLUFF)
    cv.ellipse(cx - r * 0.10, cy + r * 0.48, r * 0.52, r * 0.24, FLUFF_SHADE)
    cv.arc(cx, cy, r * 0.55, 30, 130, 4, FLUFF_SHADE)   # stuffing curl


def fluff_cluster(cv, cx, cy, spread_x, spread_y, seed):
    """Deterministic cluster of overlapping puffs (a drift of stuffing)."""
    rng = seed
    blobs = []
    for i in range(16):
        rng = (rng * 1103515245 + 12345) % (2 ** 31)
        a = (rng % 628) / 100.0
        rng = (rng * 1103515245 + 12345) % (2 ** 31)
        d = (rng % 100) / 100.0
        bx = cx + math.cos(a) * spread_x * d
        by = cy + math.sin(a) * spread_y * d
        r = 26 + (rng % 34)
        blobs.append((by, bx, r))
    blobs.sort()
    for by, bx, r in blobs:
        puff(cv, bx, by, r)


def music_note(cv, cx, cy, scale, col):
    cv.ellipse(cx, cy, 15 * scale, 11 * scale, col, rot=-18)
    cv.line((cx + 13 * scale, cy - 4 * scale),
            (cx + 13 * scale, cy - 58 * scale), 6 * scale, col)
    cv.poly([(cx + 13 * scale, cy - 58 * scale),
             (cx + 38 * scale, cy - 46 * scale),
             (cx + 38 * scale, cy - 28 * scale),
             (cx + 13 * scale, cy - 40 * scale)], col)


def draw(cv):
    # ---- room ----
    cv.rect(0, 0, 1024, 712, WALL)
    cv.rect(0, 640, 1024, 72, WALL_SHADE)          # skirting shadow band
    cv.rect(0, 700, 1024, 324, FLOOR)
    for i, y in enumerate(range(742, 1024, 56)):   # floorboards
        cv.line((0, y), (1024, y), 4, FLOOR_LINE)
    for x in range(90, 1024, 210):
        cv.line((x, 700), (x - 60, 1024), 3, FLOOR_LINE)
    cv.ell_o(512, 928, 430, 78, RUG, 5)            # rug
    cv.ellipse(512, 928, 372, 60, RUG_RING)
    cv.ellipse(512, 928, 330, 48, RUG)

    # crooked picture frame, knocked askew by the blast
    frame = [(792, 96), (966, 62), (992, 222), (818, 258)]
    cv.poly_o(frame, WOOD, 6)
    inner = [(812, 112), (952, 84), (972, 210), (832, 240)]
    cv.poly(inner, (168, 208, 226))
    cv.ellipse(920, 128, 22, 22, TAG)              # sun
    cv.poly([(818, 240), (880, 168), (928, 216), (968, 182), (974, 212),
             (836, 242)], (108, 168, 104))         # hills

    # ---- sofa ----
    cv.rrect_o(96, 336, 832, 330, 64, TEAL, 6)     # backrest
    cv.rrect_o(150, 376, 316, 238, 42, TEAL_LIGHT, 5)   # intact back cushion
    for bx, by in ((228, 452), (308, 452), (388, 452),
                   (228, 540), (308, 540), (388, 540)):
        cv.ellipse(bx, by, 9, 9, TEAL_DARK)        # buttons
    cv.rrect_o(560, 376, 316, 238, 42, TEAL_DARK, 5)    # burst cushion shell
    cv.poly([(560, 470), (640, 420), (700, 500), (790, 430), (876, 500),
             (876, 614), (560, 614)], (16, 66, 70))     # dark torn interior
    cv.rrect_o(120, 628, 784, 168, 40, TEAL, 6)    # seat base
    cv.rrect_o(196, 596, 304, 96, 32, TEAL_PALE, 5)     # surviving seat cushion
    cv.line((216, 644), (480, 644), 4, TEAL_DARK)       # its seam
    cv.rect(156, 792, 34, 74, WOOD)                # legs
    cv.rect(834, 792, 34, 74, WOOD)
    cv.rrect_o(58, 466, 156, 330, 58, TEAL, 6)     # armrests
    cv.rrect_o(810, 466, 156, 330, 58, TEAL, 6)
    cv.ellipse(136, 500, 58, 26, TEAL_LIGHT)
    cv.ellipse(888, 500, 58, 26, TEAL_LIGHT)

    # burst star-lines behind the explosion
    for ang in range(-160, -14, 18):
        a = math.radians(ang)
        x1, y1 = 640 + 250 * math.cos(a), 560 + 190 * math.sin(a)
        x2, y2 = 640 + 320 * math.cos(a), 560 + 250 * math.sin(a)
        cv.line((x1, y1), (x2, y2), 7, GOLD_DARK)

    # torn fabric flaps peeling off the dead cushion
    for flap in ([(520, 640), (452, 560), (540, 520), (572, 612)],
                 [(806, 620), (884, 540), (820, 500), (772, 596)],
                 [(640, 700), (590, 776), (700, 772), (700, 688)],
                 [(520, 700), (452, 740), (540, 776), (572, 712)]):
        cv.poly_o(flap, TEAL_DARK, 5)
        cv.poly(flap, TEAL_LIGHT)
    # escaped cushion spring, boinging out beside the dog
    spring = []
    for i in range(25):
        t = i / 24
        spring.append((792 + 66 * t, 560 - 150 * t + 18 * math.sin(t * 22)))
    cv.curve(spring, 8, GRAY)
    cv.curve(spring, 3, (196, 202, 208))

    # the great drift of stuffing the dog is enthroned in
    fluff_cluster(cv, 620, 576, 285, 128, seed=7)
    fluff_cluster(cv, 450, 640, 200, 82, seed=23)
    puff(cv, 352, 596, 52)                         # stuffing spilling wide
    puff(cv, 736, 566, 56)
    puff(cv, 788, 640, 48)

    # ---- tail, wagging with total innocence ----
    cv.curve([(668, 716), (776, 716), (844, 656), (856, 592)], 66, INK)
    cv.curve([(668, 716), (776, 716), (844, 656), (856, 592)], 52, GOLD)
    cv.curve([(836, 636), (852, 596)], 40, CREAM)

    # ---- dog body, planted proudly ----
    cv.ell_o(398, 694, 98, 82, GOLD, 6, rot=-16)   # haunches
    cv.ell_o(682, 694, 98, 82, GOLD, 6, rot=16)
    cv.ell_o(540, 584, 152, 176, GOLD, 6)          # torso
    cv.ellipse(540, 612, 94, 132, CREAM)           # chest
    for i in range(5):                             # chest fluff zigzag
        cv.poly([(486 + i * 27, 700), (500 + i * 27, 736),
                 (514 + i * 27, 700)], CREAM)
    # planted front leg (left), paw buried in fluff
    cv.line((472, 586), (458, 742), 72, INK)
    cv.line((472, 586), (458, 742), 58, GOLD)
    cv.ell_o(456, 752, 46, 30, GOLD, 5)
    for tx in (436, 458, 480):
        cv.line((tx, 736), (tx, 758), 5, GOLD_DEEP)
    # collar + tag
    cv.arc(540, 442, 104, 18, 162, 30, INK)
    cv.arc(540, 442, 104, 18, 162, 20, RED)
    cv.ell_o(540, 556, 24, 24, TAG, 4)
    cv.ellipse(540, 556, 9, 9, GOLD_DEEP)

    # ---- head: whistling, eyes anywhere but here ----
    cv.ell_o(418, 372, 50, 112, GOLD_DARK, 6, rot=16)    # ears
    cv.ell_o(662, 372, 50, 112, GOLD_DARK, 6, rot=-16)
    cv.ellipse(428, 392, 26, 76, GOLD_DEEP, rot=16)
    cv.ellipse(652, 392, 26, 76, GOLD_DEEP, rot=-16)
    cv.ell_o(540, 316, 130, 120, GOLD, 6)          # skull
    cv.ellipse(540, 252, 96, 52, (244, 188, 102))  # forehead light
    cv.ell_o(540, 382, 80, 60, CREAM, 5)           # muzzle
    cv.ell_o(540, 350, 36, 26, NOSE, 4)            # nose
    cv.ellipse(526, 340, 12, 8, (140, 116, 110))   # nose shine
    cv.line((540, 374), (540, 394), 6, INK)
    # puckered whistling lips, off to one side
    cv.ell_o(578, 408, 17, 21, (150, 84, 70), 5)
    cv.ellipse(578, 408, 7, 10, (96, 48, 42))
    cv.arc(496, 416, 30, 20, 120, 6, GOLD_DEEP)    # smug cheek crease
    # eyes glancing up-left, half-lidded, butter wouldn't melt
    for ex in (486, 594):
        cv.ell_o(ex, 300, 27, 24, WHITE, 5)
        cv.ellipse(ex - 11, 291, 11, 13, INK)      # pupils looking away
        cv.ellipse(ex - 15, 286, 4, 5, WHITE)
        cv.arc(ex, 292, 30, 195, 345, 9, GOLD)     # heavy innocent lids
        cv.arc(ex, 292, 30, 200, 340, 5, INK)
    cv.arc(482, 246, 34, 205, 320, 9, GOLD_DEEP)   # raised brows
    cv.arc(598, 246, 34, 220, 335, 9, GOLD_DEEP)
    puff(cv, 508, 200, 34)                         # fluff hat, worn proudly
    puff(cv, 562, 186, 26)
    puff(cv, 448, 420, 20)                         # fluff on cheek

    # raised front paw, drawn over the ear: "talk to the paw"
    cv.line((636, 552), (742, 438), 72, INK)
    cv.line((636, 552), (742, 438), 58, GOLD)
    cv.ell_o(766, 408, 54, 60, GOLD, 6, rot=-14)
    cv.ellipse(766, 428, 27, 23, PINK, rot=-14)    # main pad
    for px, py in ((730, 376), (760, 364), (792, 374), (812, 402)):
        cv.ellipse(px, py, 12, 15, PINK)
    puff(cv, 712, 478, 24)                         # fluff stuck to the paw

    # whistling notes drifting away from the scene of the crime
    music_note(cv, 726, 286, 0.95, INK)
    music_note(cv, 700, 176, 0.68, GOLD_DEEP)

    # torn cushion cover hanging off the seat front, stuffing spilling out
    cv.poly_o([(676, 700), (800, 688), (826, 770), (772, 736), (736, 792),
               (700, 740), (660, 772)], TEAL_DARK, 5)
    puff(cv, 748, 706, 34)
    puff(cv, 352, 734, 44)                         # dog sunk into the drift
    puff(cv, 724, 738, 46)

    # ---- fluff everywhere else ----
    fluff_cluster(cv, 300, 842, 220, 44, seed=41)  # floor drifts
    fluff_cluster(cv, 756, 856, 210, 46, seed=53)
    fluff_cluster(cv, 540, 812, 300, 36, seed=67)  # front drift over paws
    puff(cv, 136, 470, 30)                         # on the armrests
    puff(cv, 892, 462, 34)
    puff(cv, 330, 596, 28)                         # on the surviving cushion
    puff(cv, 196, 300, 24)                         # floating, still settling
    puff(cv, 880, 340, 26)
    puff(cv, 120, 640, 22)
    puff(cv, 948, 700, 28)
    for mx, my in ((196, 348), (880, 390), (948, 752)):   # settling motion
        cv.line((mx - 26, my), (mx + 26, my), 5, FLUFF_SHADE)
        cv.line((mx - 16, my + 16), (mx + 16, my + 16), 5, FLUFF_SHADE)

    # ---- speech bubble: the denial itself ----
    cv.poly_o([(330, 168), (448, 168), (446, 268)], WHITE, 6)   # tail
    cv.rrect_o(36, 34, 548, 150, 44, WHITE, 6)
    draw_text(cv, "IT WAS LIKE THAT", 310, 62, 5.2, INK)
    draw_text(cv, "WHEN I GOT HERE.", 310, 116, 5.2, INK)


def downsample(cv):
    out = bytearray(1024 * 1024 * 3)
    fb = cv.fb
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for c in range(3):
                out[o] = (fb[i0 + c] + fb[i0 + 3 + c] +
                          fb[i1 + c] + fb[i1 + 3 + c]) >> 2
                o += 1
    return out


def write_png(path, rgb):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * 1024 * 3:(y + 1) * 1024 * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw(cv)
    rgb = downsample(cv)
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = write_png(path, rgb)
    except OSError:
        path = "entry.png"
        size = write_png(path, rgb)
    print(f"wrote {path}: 1024x1024, {size} bytes")


if __name__ == "__main__":
    main()

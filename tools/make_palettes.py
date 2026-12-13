"""Generate the original palettes shipped with RetroIso.

Ramps are built in HSV-ish space with hue shifting: shadows drift cooler and
more saturated, highlights drift warmer and desaturated - the classic way
hand-made 8-bit palettes get their "painted" feel.

Usage: python3 tools/make_palettes.py
"""
import colorsys, os

OUT = os.path.join(os.path.dirname(__file__), "..", "addons", "retro_iso", "palettes")

def ramp(hue, sat, n, v_lo=0.05, v_hi=0.95, hue_shift=0.04, sat_curve=0.35, gamma=1.15):
    cols = []
    for i in range(n):
        t = i / (n - 1)
        v = v_lo + (v_hi - v_lo) * (t ** gamma)
        h = (hue - hue_shift * (1 - t) + hue_shift * 0.5 * t) % 1.0
        s = sat * (1.0 - sat_curve * t) * (0.75 + 0.25 * (1 - abs(t - 0.4)))
        r, g, b = colorsys.hsv_to_rgb(h, max(0, min(1, s)), max(0, min(1, v)))
        cols.append((round(r * 255), round(g * 255), round(b * 255)))
    return cols

def fire(n):
    # black -> deep red -> orange -> yellow -> near white
    keys = [(0.0, (8, 2, 2)), (0.25, (110, 14, 6)), (0.5, (205, 70, 12)),
            (0.75, (245, 170, 40)), (1.0, (255, 245, 200))]
    out = []
    for i in range(n):
        t = i / (n - 1)
        for (t0, c0), (t1, c1) in zip(keys, keys[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0)
                out.append(tuple(round(a + (b - a) * f) for a, b in zip(c0, c1)))
                break
    return out

def write_gpl(name, cols, comment, ranges=()):
    path = os.path.join(OUT, name + ".gpl")
    with open(path, "w") as f:
        f.write("GIMP Palette\nName: %s\nColumns: 16\n# %s\n" % (name, comment))
        for rn, start, length in ranges:
            f.write("# range %s %d %d\n" % (rn, start, length))
        for i, (r, g, b) in enumerate(cols):
            f.write("%3d %3d %3d\tc%d\n" % (r, g, b, i))
    print("wrote", path, len(cols))

def ashen256():
    # 16 ramps x 16 shades. Order matters only for palette-cycling ranges.
    specs = [
        ("grey",    0.08, 0.06),  ("ash",     0.09, 0.20),
        ("umber",   0.07, 0.45),  ("leather", 0.06, 0.60),
        ("ochre",   0.11, 0.62),  ("bone",    0.12, 0.28),
        ("rust",    0.03, 0.70),  ("blood",   0.005, 0.78),
        ("flesh",   0.075, 0.32),  ("moss",    0.20, 0.45),
        ("olive",   0.15, 0.50),  ("slate",   0.60, 0.25),
        ("steel",   0.58, 0.12),  ("arcane",  0.66, 0.55),
        ("venom",   0.30, 0.65),
    ]
    cols = []
    for _, h, s in specs:
        cols += ramp(h, s, 16)
    cols += fire(16)          # indices 240..255: fire ramp (palette cycling)
    cols[0] = (0, 0, 0)       # index 0 is true black
    return cols

def crypt32():
    cols = [(0, 0, 0)]
    cols += ramp(0.08, 0.10, 6, 0.10, 0.85)[0:6]
    cols += ramp(0.07, 0.55, 6, 0.08, 0.80)
    cols += ramp(0.02, 0.75, 5, 0.10, 0.75)
    cols += ramp(0.20, 0.45, 4, 0.10, 0.60)
    cols += ramp(0.60, 0.30, 5, 0.10, 0.70)
    cols += fire(5)
    return cols[:32]

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    write_gpl("ashen256", ashen256(), "RetroIso default 256-colour palette. Indices 240-255 = fire ramp.", [("fire", 240, 16)])
    write_gpl("crypt32", crypt32(), "RetroIso 32-colour palette for a harsher, more limited look.", [("fire", 27, 5)])

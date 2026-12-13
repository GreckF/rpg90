"""Contact sheet of rendered sprite frames, for reviewing characters.

Composites paperdoll layers (with the shadow pass at 45 % black, like the
game draws it) over a ground-coloured background, one row per look x
action x direction, one column per frame.

    python examples/mir_style/blender/contact_sheet.py RENDER_DIR OUT.png \
        [--looks "armor+hair+sword;robe+hair+staff"] [--actions idle,walk,attack] \
        [--dirs 1,5] [--zoom 2] [--crop 0.6] [--bg 7a6e4c]

--crop keeps the central fraction of each frame (frames have generous
margins for weapons). Needs Pillow (pip install pillow).
"""

import argparse
import json
import os

from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--looks", default="")
    ap.add_argument("--actions", default="")
    ap.add_argument("--dirs", default="")
    ap.add_argument("--zoom", type=int, default=1)
    ap.add_argument("--crop", type=float, default=1.0)
    ap.add_argument("--bg", default="7a6e4c")
    a = ap.parse_args()

    m = json.load(open(os.path.join(a.root, "manifest.json")))
    W, H = m["frame_size"]
    looks = [lk.split("+") for lk in a.looks.split(";")] if a.looks else [[layer] for layer in m["layers"]]
    actions = [x for x in m["actions"] if not a.actions or x["name"] in a.actions.split(",")]
    dirs = [int(d) for d in a.dirs.split(",")] if a.dirs else list(range(m["directions"]))
    bg = tuple(int(a.bg[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    cw, ch = int(W * a.crop), int(H * a.crop)
    box = ((W - cw) // 2, (H - ch) // 2, (W - cw) // 2 + cw, (H - ch) // 2 + ch)

    rows = [(lk, act, d) for lk in looks for act in actions for d in dirs]
    cols = max(act["frames"] for act in actions)
    sheet = Image.new("RGBA", (cols * cw * a.zoom, len(rows) * ch * a.zoom), bg)
    for r, (lk, act, d) in enumerate(rows):
        for f in range(act["frames"]):
            im = Image.new("RGBA", (W, H), bg)
            layers = (["_shadow"] if m.get("shadow") else []) + lk
            for layer in layers:
                p = os.path.join(a.root, layer, act["name"], "d%02d_f%03d.png" % (d, f))
                if not os.path.exists(p):
                    continue
                src = Image.open(p).convert("RGBA")
                if layer == "_shadow":
                    alpha = src.split()[3].point(lambda v: 115 if v >= 64 else 0)
                    src = Image.new("RGBA", (W, H), (0, 0, 0, 255))
                    src.putalpha(alpha)
                im.alpha_composite(src)
            im = im.crop(box).resize((cw * a.zoom, ch * a.zoom), Image.NEAREST)
            sheet.paste(im, (f * cw * a.zoom, r * ch * a.zoom))
    sheet.save(a.out)
    print("wrote %s (%d rows x %d cols)" % (a.out, len(rows), cols))


if __name__ == "__main__":
    main()

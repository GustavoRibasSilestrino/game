# -*- coding: utf-8 -*-
"""
Ferramenta de imagem (roda dentro do Python do Blender, usa so bpy + numpy).

  blender -b --python tools/imgtool.py -- crops  <config.json>
  blender -b --python tools/imgtool.py -- sbs    <config.json>

crops : recorta regioes de uma imagem, amplia e (opcional) desenha grade com
        coordenadas em PIXELS DA IMAGEM ORIGINAL.
sbs   : monta comparacoes lado a lado (referencia | render).
"""
import bpy, numpy as np, os, sys, json, math

FONT = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001",
    "8": "111101111101111", "9": "111101111001111", "-": "000000111000000", " ": "000000000000000",
    "A": "010101111101101", "B": "110101110101110", "C": "111100100100111", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "111100101101111", "H": "101101111101101",
    "I": "111010010010111", "L": "100100100100111", "M": "101111111101101", "N": "110101101101101",
    "O": "111101101101111", "P": "111101111100100", "R": "110101110101101", "S": "111100111001111",
    "T": "111010010010010", "U": "101101101101111", "V": "101101101101010", "X": "101101010101101",
    "Q": "111101101111001", "Z": "111001010100111", "J": "001001001101111", "K": "101101110101101",
    "Y": "101101010010010", "W": "101101111111101", ".": "000000000000010", ":": "000010000010000",
    "/": "001001010100100", "|": "010010010010010", "_": "000000000000111",
}


def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1].copy()
    bpy.data.images.remove(img)
    a[..., 3] = 1.0
    return a


def save(a, path):
    h, w, _ = a.shape
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = bpy.data.images.new("out", w, h, alpha=False)
    img.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def resize(a, k=None, size=None):
    h, w, _ = a.shape
    if size is None:
        H, W = max(1, int(round(h * k))), max(1, int(round(w * k)))
    else:
        W, H = size
    ys = (np.arange(H) + 0.5) * h / H - 0.5
    xs = (np.arange(W) + 0.5) * w / W - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, h - 1); y1 = np.clip(y0 + 1, 0, h - 1)
    x0 = np.clip(np.floor(xs).astype(int), 0, w - 1); x1 = np.clip(x0 + 1, 0, w - 1)
    fy = np.clip(ys - y0, 0, 1)[:, None, None].astype(np.float32)
    fx = np.clip(xs - x0, 0, 1)[None, :, None].astype(np.float32)
    top = a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx
    bot = a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx
    return (top * (1 - fy) + bot * fy).astype(np.float32)


def text(a, x, y, s, string, col=(1.0, 0.95, 0.2), bg=(0, 0, 0)):
    H, W, _ = a.shape
    string = str(string).upper()
    tw, th = len(string) * 4 * s + s, 7 * s
    x = int(max(0, min(W - tw, x))); y = int(max(0, min(H - th, y)))
    if bg is not None:
        a[y:y + th, x:x + tw, :3] = a[y:y + th, x:x + tw, :3] * 0.15 + np.array(bg, dtype=np.float32) * 0.85
    cx = x + s
    for ch in string:
        g = FONT.get(ch, FONT[" "])
        for r in range(5):
            for c in range(3):
                if g[r * 3 + c] == "1":
                    a[y + s + r * s: y + s + (r + 1) * s, cx + c * s: cx + (c + 1) * s, :3] = col
        cx += 4 * s


def grid(a, x0, y0, k, minor, major, label_scale=2):
    """a = recorte ja ampliado; (x0,y0) = canto do recorte na imagem original; k = fator"""
    H, W, _ = a.shape
    cmaj = np.array((0.1, 1.0, 1.0), dtype=np.float32)
    cmin = np.array((1.0, 1.0, 1.0), dtype=np.float32)
    sx = int(math.ceil(x0 / minor) * minor)
    while (sx - x0) * k < W:
        px = int(round((sx - x0) * k))
        if 0 <= px < W:
            if sx % major == 0:
                a[:, px, :3] = a[:, px, :3] * 0.45 + cmaj * 0.55
            else:
                a[:, px, :3] = a[:, px, :3] * 0.80 + cmin * 0.20
        sx += minor
    sy = int(math.ceil(y0 / minor) * minor)
    while (sy - y0) * k < H:
        py = int(round((sy - y0) * k))
        if 0 <= py < H:
            if sy % major == 0:
                a[py, :, :3] = a[py, :, :3] * 0.45 + cmaj * 0.55
            else:
                a[py, :, :3] = a[py, :, :3] * 0.80 + cmin * 0.20
        sy += minor
    sx = int(math.ceil(x0 / major) * major)
    while (sx - x0) * k < W:
        px = int(round((sx - x0) * k))
        text(a, px + 2, 1, label_scale, sx)
        text(a, px + 2, H - 7 * label_scale - 1, label_scale, sx)
        sx += major
    sy = int(math.ceil(y0 / major) * major)
    while (sy - y0) * k < H:
        py = int(round((sy - y0) * k))
        text(a, 1, py + 2, label_scale, sy, col=(1.0, 0.6, 1.0))
        text(a, W - (len(str(sy)) * 4 + 1) * label_scale - 1, py + 2, label_scale, sy, col=(1.0, 0.6, 1.0))
        sy += major


def do_crops(cfg):
    cache = {}
    base = cfg.get("base", "")
    out = os.path.join(base, cfg["out"])
    for c in cfg["crops"]:
        src = os.path.join(base, c["src"])
        if src not in cache:
            cache[src] = load(src)
        a = cache[src]
        x0, y0, x1, y1 = c["box"]
        k = c.get("scale", 2)
        crop = resize(a[y0:y1, x0:x1], k)
        if c.get("clean", True):
            save(crop, os.path.join(out, c["name"] + ".png"))
        if c.get("grid"):
            g = crop.copy()
            grid(g, x0, y0, k, c["grid"][0], c["grid"][1])
            save(g, os.path.join(out, c["name"] + "_grade.png"))
        print("CROP", c["name"], crop.shape[1], "x", crop.shape[0])


def fit(a, W, H, bg=(0.06, 0.03, 0.10)):
    h, w, _ = a.shape
    k = min(W / w, H / h)
    r = resize(a, k)
    o = np.empty((H, W, 4), dtype=np.float32)
    o[..., :3] = bg; o[..., 3] = 1
    oy, ox = (H - r.shape[0]) // 2, (W - r.shape[1]) // 2
    o[oy:oy + r.shape[0], ox:ox + r.shape[1]] = r
    return o


def do_sbs(cfg):
    base = cfg.get("base", "")
    out = os.path.join(base, cfg["out"])
    for p in cfg["pairs"]:
        W, H = p.get("cell", [760, 700])
        cells = []
        for item in p["images"]:
            a = load(os.path.join(base, item["src"]))
            if "box" in item:
                x0, y0, x1, y1 = item["box"]
                a = a[y0:y1, x0:x1]
            c = fit(a, W, H)
            text(c, 6, 6, 3, item.get("label", ""), col=(1, 1, 1))
            cells.append(c)
        gap = np.zeros((H, 6, 4), dtype=np.float32); gap[..., 3] = 1; gap[..., :3] = (1, 1, 1)
        row = []
        for i, c in enumerate(cells):
            if i: row.append(gap)
            row.append(c)
        save(np.concatenate(row, axis=1), os.path.join(out, p["name"] + ".png"))
        print("SBS", p["name"])


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    mode, cfgpath = argv[0], argv[1]
    with open(cfgpath, encoding="utf-8") as f:
        cfg = json.load(f)
    if not cfg.get("base"):
        cfg["base"] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    {"crops": do_crops, "sbs": do_sbs}[mode](cfg)

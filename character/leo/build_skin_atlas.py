# build_skin_atlas.py : يجمع ملفات شخصية واحدة في skin.png واحد
# الاستخدام:  python build_skin_atlas.py character\ny_mafia
# الملفات المقروءة من المجلد: head hair arms torso legs shoes (.png) و sleeves.png اختياري
import os
import sys
from PIL import Image

SIZE = 1024
# يجب أن تطابق ATLAS_REGIONS في sa.py تماماً: (x0, y0, x1, y1) كنسبة، y من الأعلى
REGIONS = {
    "head":    (0.0,     0.0,      0.5, 0.5),
    "torso":   (0.0,     0.5,      0.5, 1.0),
    "hair":    (0.5,     0.0,      1.0, 0.15625),
    "arms":    (0.5,     0.15625,  1.0, 0.34375),
    "sleeves": (0.5,     0.34375,  1.0, 0.5),
    "legs":    (0.5,     0.5,      1.0, 0.84375),
    "shoes":   (0.5,     0.84375,  1.0, 1.0),
}
FALLBACK = {"sleeves": "torso"}  # الكمّ يأخذ من torso.png إن لم يوجد sleeves.png


def main(folder):
    atlas = Image.new("RGB", (SIZE, SIZE), (128, 128, 128))
    for key, (x0, y0, x1, y1) in REGIONS.items():
        box = (round(x0 * SIZE), round(y0 * SIZE), round(x1 * SIZE), round(y1 * SIZE))
        w, h = box[2] - box[0], box[3] - box[1]
        path = os.path.join(folder, key + ".png")
        if not os.path.exists(path) and key in FALLBACK:
            path = os.path.join(folder, FALLBACK[key] + ".png")
        if not os.path.exists(path):
            print("مفقود:", key + ".png (ستبقى المنطقة رمادية)")
            continue
        im = Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS)
        atlas.paste(im, (box[0], box[1]))
        print("وُضع %-8s -> %dx%d" % (key, w, h))
    out = os.path.join(folder, "skin.png")
    atlas.save(out, optimize=True)
    print("تم:", out)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("python build_skin_atlas.py character\\<اسم_الشخصية>")
        sys.exit(1)
    main(sys.argv[1])

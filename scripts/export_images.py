"""
Exports the product photos referenced in scripts/catalog.json from the source PDF,
auto-crops transparent padding, resizes, and saves optimized WebP files into
public/images/products/<category-slug>/<item-id>.webp.

Also exports the logo (color + a white silhouette variant for dark backgrounds)
and a square favicon source. Read-only w.r.t. the PDF; never deletes originals.
"""
import fitz
import json
import os
from io import BytesIO
from PIL import Image, ImageFilter

ROOT = os.path.join(os.path.dirname(__file__), "..")
PDF_PATH = os.path.join(ROOT, "Каталог ЛЛ.pdf")
CATALOG_PATH = os.path.join(ROOT, "src", "data", "catalog.json")
OUT_DIR = os.path.join(ROOT, "public", "images", "products")
LOGO_OUT_DIR = os.path.join(ROOT, "public", "images", "logo")

MAX_LONG_SIDE = 1400
WEBP_QUALITY = 82
LOGO_XREF = 326  # cover page emblem, see audit


def autocrop(img: Image.Image) -> Image.Image:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    alpha = img.split()[-1]
    bbox = alpha.getbbox()
    if bbox:
        # small transparent margin for breathing room
        pad = 6
        l, t, r, b = bbox
        l = max(0, l - pad)
        t = max(0, t - pad)
        r = min(img.width, r + pad)
        b = min(img.height, b + pad)
        img = img.crop((l, t, r, b))
    return img


def despeckle_alpha(img: Image.Image, low_cut=12) -> Image.Image:
    """Remove stray noise pixels left over from background removal:
    drop faint near-transparent haze, then morphologically open the alpha
    mask (erode+dilate) to delete isolated few-pixel specks outside the
    main subject while leaving the subject's own edges intact."""
    r, g, b, a = img.split()
    a = a.point(lambda v: 0 if v < low_cut else v)
    opened = a.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    # keep opened mask only where it still has signal; avoids nuking thin
    # legitimate details by blending back a touch of the original alpha
    a = Image.composite(a, Image.new("L", a.size, 0), opened.point(lambda v: 255 if v > 0 else 0))
    return Image.merge("RGBA", (r, g, b, a))


def resize_cap(img: Image.Image, max_side: int) -> Image.Image:
    w, h = img.size
    longest = max(w, h)
    if longest <= max_side:
        return img
    scale = max_side / longest
    return img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)


def save_webp(img: Image.Image, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "WEBP", quality=WEBP_QUALITY, method=6)


def main():
    catalog = json.load(open(CATALOG_PATH, encoding="utf-8"))
    doc = fitz.open(PDF_PATH)

    xref_cache = {}

    def extract_rgba(xref):
        """doc.extract_image() ignores the PDF /SMask soft-mask object that
        Canva stores transparency in, which silently returns an opaque RGB
        photo on a flat black backdrop for every product shot in this file.
        Rebuild the real alpha by pulling the base pixmap + its SMask and
        merging them."""
        pix = fitz.Pixmap(doc, xref)
        if pix.colorspace and pix.colorspace.n not in (1, 3):
            pix = fitz.Pixmap(fitz.csRGB, pix)
        key = doc.xref_get_key(xref, "SMask")
        if key and key[0] == "xref":
            smask_xref = int(key[1].split()[0])
            mask_pix = fitz.Pixmap(doc, smask_xref)
            pix = fitz.Pixmap(pix, mask_pix)
        return Image.open(BytesIO(pix.tobytes("png"))).convert("RGBA")

    def get_pil(xref):
        if xref not in xref_cache:
            xref_cache[xref] = extract_rgba(xref)
        return xref_cache[xref].copy()

    count = 0
    manifest = []
    for cat in catalog:
        cat_dir = os.path.join(OUT_DIR, cat["slug"])
        for item in cat["items"]:
            img = get_pil(item["xref"])
            img = autocrop(img)
            img = despeckle_alpha(img)
            img = autocrop(img)  # re-trim now that stray edge noise is gone
            img = resize_cap(img, MAX_LONG_SIDE)
            rel_path = f"images/products/{cat['slug']}/{item['id']}.webp"
            out_path = os.path.join(ROOT, "public", rel_path)
            save_webp(img, out_path)
            item["image"] = "/" + rel_path.replace(os.sep, "/")
            manifest.append((item["id"], img.size))
            count += 1

    with open(CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    # --- logo exports ---
    logo = get_pil(LOGO_XREF)
    logo = autocrop(logo)

    os.makedirs(LOGO_OUT_DIR, exist_ok=True)
    # 1) color, full-ish res, capped so it's not absurdly large
    logo_color = resize_cap(logo, 2000)
    logo_color.save(os.path.join(LOGO_OUT_DIR, "logo-color.webp"), "WEBP", quality=95, method=6, lossless=False)
    logo_color.save(os.path.join(LOGO_OUT_DIR, "logo-color.png"), "PNG")

    # 2) white silhouette (same alpha mask, solid white fill) for dark backgrounds
    alpha = logo.split()[-1]
    white_fill = Image.new("RGBA", logo.size, (255, 255, 255, 255))
    white_fill.putalpha(alpha)
    white_fill = resize_cap(white_fill, 2000)
    white_fill.save(os.path.join(LOGO_OUT_DIR, "logo-white.webp"), "WEBP", quality=95, method=6)
    white_fill.save(os.path.join(LOGO_OUT_DIR, "logo-white.png"), "PNG")

    # 3) favicon source: square canvas, logo centered, transparent bg (then
    #    build script / build step can rasterize to multiple sizes later)
    side = max(logo.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(logo, ((side - logo.width) // 2, (side - logo.height) // 2), logo)
    favicon_src = square.resize((512, 512), Image.LANCZOS)
    favicon_src.save(os.path.join(LOGO_OUT_DIR, "favicon-512.png"), "PNG")
    favicon_src.resize((32, 32), Image.LANCZOS).save(os.path.join(LOGO_OUT_DIR, "favicon-32.png"), "PNG")
    favicon_src.resize((180, 180), Image.LANCZOS).save(os.path.join(LOGO_OUT_DIR, "apple-touch-icon.png"), "PNG")

    doc.close()
    print("exported products:", count)
    print("logo exports written to", LOGO_OUT_DIR)


if __name__ == "__main__":
    main()

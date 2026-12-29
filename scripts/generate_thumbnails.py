"""
Generates right-sized grid thumbnails from the already-clean product WebPs
(public/images/products/**/*.webp) without touching the PDF or re-running the
slow alpha-reconstruction pipeline. The catalog grid cells render at roughly
170-460px depending on breakpoint; the originals are capped at 1400px long
side for the lightbox, which is unnecessarily heavy for the grid.

Writes "<slug>-thumb.webp" next to each original and adds "imageThumb" to
src/data/catalog.json. Originals are kept untouched for the lightbox.
"""
import json
import os
from PIL import Image

ROOT = os.path.join(os.path.dirname(__file__), "..")
CATALOG_PATH = os.path.join(ROOT, "src", "data", "catalog.json")
PUBLIC_DIR = os.path.join(ROOT, "public")

THUMB_MAX_SIDE = 560
THUMB_QUALITY = 80


def main():
    catalog = json.load(open(CATALOG_PATH, encoding="utf-8"))
    count = 0
    saved_bytes = 0

    for cat in catalog:
        for item in cat["items"]:
            src_rel = item["image"].lstrip("/")
            src_path = os.path.join(PUBLIC_DIR, src_rel)
            base, ext = os.path.splitext(src_rel)
            thumb_rel = f"{base}-thumb{ext}"
            thumb_path = os.path.join(PUBLIC_DIR, thumb_rel)

            with Image.open(src_path) as img:
                w, h = img.size
                longest = max(w, h)
                if longest > THUMB_MAX_SIDE:
                    scale = THUMB_MAX_SIDE / longest
                    img = img.resize(
                        (max(1, round(w * scale)), max(1, round(h * scale))),
                        Image.LANCZOS,
                    )
                img.save(thumb_path, "WEBP", quality=THUMB_QUALITY, method=6)

            orig_size = os.path.getsize(src_path)
            thumb_size = os.path.getsize(thumb_path)
            saved_bytes += max(0, orig_size - thumb_size)

            item["imageThumb"] = "/" + thumb_rel.replace(os.sep, "/")
            count += 1

    with open(CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    print("thumbnails generated:", count)
    print(f"estimated grid payload reduction: {saved_bytes / 1024 / 1024:.1f} MB (vs serving originals in the grid)")


if __name__ == "__main__":
    main()

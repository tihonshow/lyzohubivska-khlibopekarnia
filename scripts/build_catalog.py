"""
Turns scripts/catalog_raw.json (raw page/xref/name/subtitle/weight data) into the
final catalog used by the site: scripts/catalog.json.

Responsibilities:
 - assign the 12 final category names/slugs from the master task (page 12 is split
   into "Торти" / "Гастрономія" using the "Гастрономія" section marker position)
 - build a human display name (name + subtitle)
 - build an ascii slug/id per product and per category (used for filenames + anchors)
 - leave `xref` in place so the image-export step can find the right PNG
"""
import json
import os
import re

RAW_PATH = os.path.join(os.path.dirname(__file__), "catalog_raw.json")
OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "src", "data", "catalog.json")

CATEGORY_ORDER = [
    "Хліб",
    "Хліб житній",
    "Здоба",
    "Штрудель та солодкі пироги",
    "Бріош та випічка",
    "Піца, Сіннабон та пироги",
    "Пироги смажені",
    "Заварні тістечка та кекси",
    "Рулети, слойки та круасани",
    "Торти",
    "Гастрономія",
    "Соління",
]

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie",
    "ж": "zh", "з": "z", "и": "y", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l",
    "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ь": "",
    "ю": "iu", "я": "ia", "'": "", "’": "", "ʼ": "",
}


def slugify(text):
    text = text.lower()
    out = []
    for ch in text:
        if ch in TRANSLIT:
            out.append(TRANSLIT[ch])
        elif ch.isalnum():
            out.append(ch)
        else:
            out.append("-")
    slug = re.sub(r"-+", "-", "".join(out)).strip("-")
    return slug


def main():
    pages = json.load(open(RAW_PATH, encoding="utf-8"))

    category_slugs = {name: slugify(name) for name in CATEGORY_ORDER}
    categories = {name: {"name": name, "slug": category_slugs[name], "items": []} for name in CATEGORY_ORDER}

    seen_slugs = {}

    for page in pages:
        pno = page["page"]
        marker_y = None
        if page["section_markers"]:
            marker_y = page["section_markers"][0]["bbox"][1]

        for prod in page["products"]:
            name = prod["name"] or ""
            subtitle = prod["subtitle"]
            full_name = f"{name} {subtitle}".strip() if subtitle else name

            # category assignment
            if pno == 11:
                category = "Торти"
            elif pno == 12:
                icy = (prod["image_bbox"][1] + prod["image_bbox"][3]) / 2
                category = "Торти" if (marker_y is None or icy < marker_y) else "Гастрономія"
            else:
                category = {
                    2: "Хліб", 3: "Хліб житній", 4: "Здоба",
                    5: "Штрудель та солодкі пироги", 6: "Бріош та випічка",
                    7: "Піца, Сіннабон та пироги", 8: "Пироги смажені",
                    9: "Заварні тістечка та кекси", 10: "Рулети, слойки та круасани",
                    13: "Соління",
                }[pno]

            base_slug = slugify(full_name) or f"item-{prod['xref']}"
            slug = base_slug
            n = seen_slugs.get(base_slug, 0)
            if n:
                slug = f"{base_slug}-{n+1}"
            seen_slugs[base_slug] = n + 1

            categories[category]["items"].append({
                "id": slug,
                "name": name,
                "subtitle": subtitle,
                "fullName": full_name,
                "weight": prod["weight"],
                "xref": prod["xref"],
                "sourcePage": pno,
            })

    result = [categories[name] for name in CATEGORY_ORDER]

    total = sum(len(c["items"]) for c in result)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("wrote", OUT_PATH)
    print("total products:", total)
    for c in result:
        print(f"  {c['name']} ({c['slug']}): {len(c['items'])}")


if __name__ == "__main__":
    main()

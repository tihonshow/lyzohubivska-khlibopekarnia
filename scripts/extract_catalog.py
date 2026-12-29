"""
Extracts structured catalog data (category -> products -> name/weight/image xref)
from the source PDF using row/column clustering (robust against rotated product
photos whose raw bbox size varies a lot). Read-only: never modifies the source PDF.
"""
import fitz
import json
import re
import os

PDF_PATH = os.path.join(os.path.dirname(__file__), "..", "Каталог ЛЛ.pdf")
OUT_PATH = os.path.join(os.path.dirname(__file__), "catalog_raw.json")

WEIGHT_RE = re.compile(r"^(\d+)\s*\D$")  # last char is a glyph meaning grams (one PDF badge has a font glitch: "u" instead of "г")
HEADER_TEXT = "Лизогубівська Хлібопекарня"
SECTION_MARKERS = {"Гастрономія"}
# lines that visually contain two product titles glued onto one PDF text line
# (same baseline, small gap) -> split before re-pairing with columns
MULTI_TITLE_RE = re.compile(r'(?<=[”»])\s+(?=[А-ЯЁІЇЄҐ])')

CATEGORIES = {
    2: "Хліб",
    3: "Хліб житній",
    4: "Здоба",
    5: "Штрудель та солодкі пироги",
    6: "Бріош та випічка",
    7: "Піца, Сіннабон та пироги",
    8: "Пироги смажені",
    9: "Заварні тістечка та кекси",
    10: "Рулети, слойки та круасани",
    11: "Торти",
    12: "Торти / Гастрономія",
    13: "Соління",
}


def cy(b):
    return (b[1] + b[3]) / 2


def cx(b):
    return (b[0] + b[2]) / 2


def x_overlap(a, b):
    lo = max(a[0], b[0])
    hi = min(a[2], b[2])
    return max(0, hi - lo)


def merge_wrapped_lines(lines, dy_min=-5, dy_max=50, min_overlap_frac=0.4, sep=" "):
    """Merge text lines that wrap onto following line(s) of the same label
    (close vertically, large horizontal overlap) into single entries."""
    lines = sorted(lines, key=lambda it: (it["bbox"][1], it["bbox"][0]))
    merged = []
    for it in lines:
        placed = False
        for m_it in merged:
            dy = it["bbox"][1] - m_it["bbox"][3]
            ov = x_overlap(it["bbox"], m_it["bbox"])
            min_w = min(it["bbox"][2] - it["bbox"][0], m_it["bbox"][2] - m_it["bbox"][0])
            if dy_min <= dy < dy_max and ov > min_overlap_frac * min_w:
                m_it["text"] = (m_it["text"] + sep + it["text"]).strip()
                m_it["bbox"] = [
                    min(m_it["bbox"][0], it["bbox"][0]),
                    min(m_it["bbox"][1], it["bbox"][1]),
                    max(m_it["bbox"][2], it["bbox"][2]),
                    max(m_it["bbox"][3], it["bbox"][3]),
                ]
                placed = True
                break
        if not placed:
            merged.append(dict(it))
    return merged


def cluster_rows(items, key_fn, gap):
    """items: list of dict with 'bbox'. Returns list of rows (list of items), sorted top-to-bottom."""
    if not items:
        return []
    items = sorted(items, key=lambda it: key_fn(it["bbox"]))
    rows = [[items[0]]]
    for it in items[1:]:
        if key_fn(it["bbox"]) - key_fn(rows[-1][-1]["bbox"]) > gap:
            rows.append([it])
        else:
            rows[-1].append(it)
    for row in rows:
        row.sort(key=lambda it: cx(it["bbox"]))
    return rows


def main():
    doc = fitz.open(PDF_PATH)
    pages_out = []

    for pno in range(1, 13):  # 0-indexed pages 2..13
        page = doc[pno]
        d = page.get_text("dict")

        name_spans = []
        weight_spans = []
        sub_spans = []
        section_markers = []
        adlery_lines = []

        for block in d["blocks"]:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                line_text = "".join(s["text"] for s in line["spans"]).strip()
                if not line_text:
                    continue
                fonts = {s["font"] for s in line["spans"]}
                bbox = [
                    min(s["bbox"][0] for s in line["spans"]),
                    min(s["bbox"][1] for s in line["spans"]),
                    max(s["bbox"][2] for s in line["spans"]),
                    max(s["bbox"][3] for s in line["spans"]),
                ]
                is_adlery = any("AdleryPro" in f for f in fonts)
                if line_text == HEADER_TEXT:
                    continue
                if line_text in SECTION_MARKERS:
                    section_markers.append({"text": line_text, "bbox": bbox})
                    continue
                m = WEIGHT_RE.match(line_text)
                if is_adlery and m:
                    weight_spans.append({"text": f"{m.group(1)} г", "bbox": bbox})
                elif is_adlery:
                    adlery_lines.append({"text": line_text, "bbox": bbox})
                else:
                    sub_spans.append({"text": line_text, "bbox": bbox})

        # merge AdleryPro lines that wrap onto a second line of the SAME title
        # (close vertically, large horizontal overlap) before anything else
        merged = merge_wrapped_lines(adlery_lines)

        # merge multi-line subtitles (e.g. a long flavour list spanning 3 lines)
        sub_spans = merge_wrapped_lines(sub_spans, dy_min=-10, dy_max=35, sep=" ")

        # split lines that glue two side-by-side titles together on one baseline
        for m_it in merged:
            parts = MULTI_TITLE_RE.split(m_it["text"])
            if len(parts) > 1:
                total_chars = sum(len(p) for p in parts)
                x0 = m_it["bbox"][0]
                width = m_it["bbox"][2] - x0
                consumed = 0
                for p in parts:
                    frac0 = consumed / total_chars
                    consumed += len(p)
                    frac1 = consumed / total_chars
                    sub_bbox = [x0 + width * frac0, m_it["bbox"][1], x0 + width * frac1, m_it["bbox"][3]]
                    name_spans.append({"text": p, "bbox": sub_bbox})
            else:
                name_spans.append(m_it)

        raw_imgs = page.get_image_info(xrefs=True)
        by_xref = {}
        for im in raw_imgs:
            xr = im.get("xref")
            b = im["bbox"]
            if xr in by_xref:
                ob = by_xref[xr]
                by_xref[xr] = [min(ob[0], b[0]), min(ob[1], b[1]), max(ob[2], b[2]), max(ob[3], b[3])]
            else:
                by_xref[xr] = list(b)
        images = [{"xref": xr, "bbox": b} for xr, b in by_xref.items()]

        img_rows = cluster_rows(images, cy, gap=140)
        name_rows = cluster_rows(name_spans, lambda b: b[1], gap=140)
        weight_rows = cluster_rows(weight_spans, lambda b: b[1], gap=140)

        products = []
        warnings = []

        n_rows = len(img_rows)
        if len(name_rows) != n_rows:
            warnings.append(f"row count mismatch: images={n_rows} names={len(name_rows)}")
        if len(weight_rows) != n_rows:
            warnings.append(f"row count mismatch: images={n_rows} weights={len(weight_rows)}")

        for ri in range(n_rows):
            irow = img_rows[ri]
            nrow = name_rows[ri] if ri < len(name_rows) else []
            wrow = weight_rows[ri] if ri < len(weight_rows) else []
            if len(nrow) != len(irow):
                warnings.append(f"row {ri}: images={len(irow)} names={len(nrow)}")
            if len(wrow) != len(irow):
                warnings.append(f"row {ri}: images={len(irow)} weights={len(wrow)}")

            for ci, img in enumerate(irow):
                name_item = nrow[ci] if ci < len(nrow) else None
                weight_item = wrow[ci] if ci < len(wrow) else None
                name_text = name_item["text"] if name_item else None
                weight_text = weight_item["text"] if weight_item else None

                subtitle = None
                if name_item:
                    name_bbox = name_item["bbox"]
                    best_sub = None
                    best_sdy = 1e9
                    for ss in sub_spans:
                        sb = ss["bbox"]
                        if ss.get("_used"):
                            continue
                        ov = x_overlap(img["bbox"], sb)
                        if ov <= 0:
                            continue
                        dy = sb[1] - name_bbox[3]
                        if -25 <= dy < 60 and dy < best_sdy:
                            best_sdy = dy
                            best_sub = ss
                    if best_sub is not None:
                        subtitle = best_sub["text"]
                        best_sub["_used"] = True

                products.append({
                    "xref": img["xref"],
                    "image_bbox": [round(v, 1) for v in img["bbox"]],
                    "name": name_text,
                    "subtitle": subtitle,
                    "weight": weight_text,
                })

        pages_out.append({
            "page": pno + 1,
            "category_hint": CATEGORIES.get(pno + 1),
            "row_count": n_rows,
            "products": products,
            "section_markers": [{"text": s["text"], "bbox": [round(v, 1) for v in s["bbox"]]} for s in section_markers],
            "warnings": warnings,
        })

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(pages_out, f, ensure_ascii=False, indent=2)

    doc.close()
    print("wrote", OUT_PATH)
    total = sum(len(p["products"]) for p in pages_out)
    print("total products:", total)
    for p in pages_out:
        if p["warnings"]:
            print("PAGE", p["page"], p["warnings"])


if __name__ == "__main__":
    main()

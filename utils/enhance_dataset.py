import json
import re
import unicodedata
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / 'data' / 'vietnam_recipes_1000.json'
OUT_PATH = Path(__file__).resolve().parent.parent / 'data' / 'vietnam_recipes_1000_enhanced.json'

def strip_accents(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize('NFD', text)
    return ''.join(ch for ch in text if unicodedata.category(ch) != 'Mn')

def normalize(s: str) -> str:
    s = (s or "").lower().strip()
    s = strip_accents(s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s

MEAT_RULES = [
    (r"\bb[oòóồốôơ]\b|\bluc lac\b|\bbifstek\b", "thịt bò"),
    (r"\bheo\b|\blo[nn]\b|\bsuon\b|\bbun cha\b|\bduong chau\b|\bcom tam\b", "thịt heo"),
    (r"\bga\b|\bph[oơ] ga\b|\bg[aàá]\b", "thịt gà"),
    (r"\bvit\b", "thịt vịt"),
    (r"\bca\b|\bcha ca\b|\bla vong\b|\bhai san\b|\bca loc\b|\bca hoi\b", "thịt cá"),
    (r"\btom\b|\bt[eé]p\b|\btom thit\b", "tôm"),
]

# Generic step templates by type (fallback)
STEP_TEMPLATES = {
    "mon nuoc": [
        "Sơ chế xương/rau củ, rửa sạch (5–10 phút).",
        "Nướng sơ hành/gừng cho dậy mùi (tuỳ món, 3–5 phút).",
        "Ninh nước dùng lửa nhỏ 80–90°C trong 45–90 phút (vớt bọt định kỳ).",
        "Chần sợi/bánh 10–20 giây để không bở, để ráo.",
        "Nêm: muối 1–2% theo nước, đường/đá viên cho trong, nước mắm vừa ăn.",
        "Trụng sợi/bánh, xếp thịt/rau thơm, chan nước dùng nóng (85–90°C)."
    ],
    "mon xao": [
        "Sơ chế, để khô bề mặt để xào không bắn (5 phút).",
        "Ướp nguyên liệu chính 10–20 phút (tỏi, tiêu, nước mắm/đường).",
        "Làm nóng chảo đến 180–200°C (khói nhẹ), phi thơm tỏi 10–15 giây.",
        "Xào lửa lớn 3–5 phút, đảo nhanh tay để giữ độ giòn.",
        "Điều chỉnh sốt: thêm 10–30 ml nước/stock cho bóng, nêm lại vừa ăn.",
        "Tắt bếp, thêm hành lá/tiêu, bày ra đĩa."
    ],
    "mon chien": [
        "Sơ chế và thấm khô (quan trọng để giòn).",
        "Ướp nhẹ muối/tiêu hoặc áo bột mỏng (tuỳ món).",
        "Làm nóng dầu 165–175°C; chiên 4–7 phút đến vàng giòn (tuỳ kích cỡ).",
        "Vớt ra giấy thấm dầu 1–2 phút, rắc gia vị (nếu dùng).",
        "Pha nước chấm (nếu có) và dùng nóng."
    ],
    "mon nuong": [
        "Làm nóng lò 180–200°C trước 10 phút.",
        "Ướp nguyên liệu 20–30 phút cho thấm.",
        "Nướng 12–20 phút tuỳ độ dày, lật giữa chừng; tâm đạt 70–75°C (thịt gia cầm) / 60–65°C (bò heo chín vừa).",
        "Để nghỉ 3–5 phút trước khi cắt, bày ra đĩa."
    ],
    "mac dinh": [
        "Sơ chế nguyên liệu: rửa sạch, cắt miếng vừa ăn.",
        "Ướp nguyên liệu chính 10–15 phút với gia vị cơ bản.",
        "Nấu/chiên/xào/hấp cho đến khi chín, nêm nếm vừa ăn.",
        "Bày ra đĩa/tô, thêm hành lá/tiêu và dùng nóng."
    ]
}


def guess_meat_from_title(title: str) -> str | None:
    t = normalize(title)
    for pat, meat in MEAT_RULES:
        if re.search(pat, t):
            return meat
    return None


def replace_generic_meat(ingredients: list[str], meat_hint: str | None) -> list[str]:
    if not ingredients:
        return ingredients
    out = []
    for item in ingredients:
        it_norm = normalize(item)
        if meat_hint and re.fullmatch(r"thit|thit \w+", it_norm):
            # replace fully generic or ambiguous
            out.append(meat_hint)
        elif meat_hint and it_norm.startswith("thit ") and "thit " in item.lower():
            # keep specific meats as is; only adjust generic 'thịt'
            out.append(item)
        elif it_norm == "thit":
            out.append(meat_hint or item)
        else:
            out.append(item)
    return out


GENERIC_PATTERNS = [
    re.compile(r"^sơ chế nguyên liệu", re.I),
    re.compile(r"^ướp gia vị", re.I),
    re.compile(r"nấu/chiên/xào/hấp", re.I),
]

def is_generic_step(s: str) -> bool:
    t = s.strip().lower()
    return any(p.search(t) for p in GENERIC_PATTERNS)

def enrich_steps(loai_mon: str, steps: list[str], title: str, ingredients: list[str] | None = None) -> tuple[list[str], dict]:
    steps = steps or []
    base = [s.strip() for s in steps if str(s).strip()]
    l = normalize(loai_mon)
    t = normalize(title)
    # decide style
    if "nuoc" in l or any(k in t for k in ["pho","bun","hu tieu","sup"]):
        tmpl = STEP_TEMPLATES["mon nuoc"]
        meta = {"method": "nước", "simmer_temp_c": "80–90", "simmer_minutes": "45–90"}
    elif "xao" in l:
        tmpl = STEP_TEMPLATES["mon xao"]
        meta = {"method": "xào", "pan_temp_c": "180–200", "stir_minutes": "3–5"}
    elif "chien" in l or "ran" in l:
        tmpl = STEP_TEMPLATES["mon chien"]
        meta = {"method": "chiên", "oil_temp_c": "165–175", "fry_minutes": "4–7"}
    elif "nuong" in l or any(k in t for k in ["nuong","bake"]):
        tmpl = STEP_TEMPLATES["mon nuong"]
        meta = {"method": "nướng", "oven_temp_c": "180–200", "bake_minutes": "12–20"}
    else:
        tmpl = STEP_TEMPLATES["mac dinh"]
        meta = {"method": "mặc định"}

    # Build cue-based specialization
    ingredients = ingredients or []
    ing_norm = ' '.join(normalize(x) for x in ingredients)
    cues: list[str] = []
    if any(k in ing_norm for k in ["bun","pho","mi","banh pho","hu tieu"]):
        cues.append("Chần sợi/bánh 10–20 giây trước khi dùng để sợi dai vừa.")
    if any(k in ing_norm for k in ["nuoc mam","nuoc sot","nuoc cham"]):
        cues.append("Pha nước chấm: nước mắm 2, đường 2, nước 6, chanh 1 (tuỳ khẩu vị).")
    if any(k in ing_norm for k in ["dau an","chien","ran"]):
        cues.append("Làm nóng dầu 170°C; chiên đến vàng giòn rồi thấm dầu.")
    if any(k in ing_norm for k in ["lo nuong","nuong"]):
        cues.append("Làm nóng lò 190°C; nướng 12–20 phút, trở giữa chừng.")
    if any(k in ing_norm for k in ["hanh","toi","sa"]):
        cues.append("Phi thơm hành/tỏi/sả 10–20 giây cho dậy mùi rồi mới cho nguyên liệu chính.")

    # If provided steps are short or mostly generic, extend with template + cues
    generic_ratio = (sum(1 for s in base if is_generic_step(s)) / max(1, len(base))) if base else 1.0
    if len(base) < 4 or generic_ratio >= 0.5:
        merged: list[str] = []
        seen = set()
        for s in base + tmpl + cues:
            if not s:
                continue
            key = s.strip()
            if key not in seen:
                seen.add(key)
                merged.append(key)
        return merged[:10], meta
    # ensure has a closing step
    if not any("bày" in s.lower() or "trình bày" in s.lower() for s in base):
        base.append("Bày ra đĩa/tô, thêm hành lá/tiêu và dùng nóng.")
    return base[:12], meta


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"Dataset not found: {DATA_PATH}")
    with DATA_PATH.open('r', encoding='utf-8') as f:
        data = json.load(f)

    out = []
    for rec in data:
        title = rec.get('ten_mon', '')
        meat_hint = guess_meat_from_title(title)
        ing = rec.get('nguyen_lieu', [])
        ing2 = replace_generic_meat(ing, meat_hint)
        steps = rec.get('buoc_lam', [])
        steps2, meta = enrich_steps(rec.get('loai_mon', ''), steps, title, rec.get('nguyen_lieu', []))
        rec2 = dict(rec)
        rec2['nguyen_lieu'] = ing2
        rec2['buoc_lam'] = steps2
        # attach meta if not already present
        rec2.setdefault('meta', {}).update(meta)
        # rough totals if missing
        if 'time_minutes' not in rec2:
            # estimate from method
            est = 20
            if meta.get('method') == 'nước':
                est = 60
            elif meta.get('method') == 'chiên':
                est = 15
            elif meta.get('method') == 'xào':
                est = 12
            elif meta.get('method') == 'nướng':
                est = 25
            rec2['time_minutes'] = est
        out.append(rec2)

    with OUT_PATH.open('w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"Wrote enhanced dataset: {OUT_PATH} ({len(out)} records)")

if __name__ == '__main__':
    main()

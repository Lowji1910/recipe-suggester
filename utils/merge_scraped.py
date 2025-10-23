import json
from pathlib import Path
from typing import Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_JSON = BASE_DIR / 'data' / 'vietnam_recipes_1000.json'
ENH_JSON = BASE_DIR / 'data' / 'vietnam_recipes_1000_enhanced.json'
SCRAPED_SUMMARY = BASE_DIR / 'data' / 'scraped_steps.json'
OUT_JSON = BASE_DIR / 'data' / 'vietnam_recipes_1000_web_enhanced.json'


def load_json(p: Path):
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else []


def main(inplace: bool = False):
    base = load_json(ENH_JSON if ENH_JSON.exists() else SRC_JSON)
    scraped: Dict[str, Any] = json.loads(SCRAPED_SUMMARY.read_text(encoding='utf-8')) if SCRAPED_SUMMARY.exists() else {}

    # Build map from name to scraped steps
    s_map: Dict[str, Dict[str, Any]] = {k: v for k, v in scraped.items() if v and v.get('steps')}

    merged = []
    for rec in base:
        name = rec.get('ten_mon')
        out = dict(rec)
        info = s_map.get(name)
        if info and info.get('steps'):
            # prefer scraped steps if richer than current
            cur_steps = rec.get('buoc_lam') or []
            new_steps = info['steps']
            if len(new_steps) >= max(4, len(cur_steps)):
                out['buoc_lam'] = new_steps
                out.setdefault('meta', {})['source_url'] = info.get('source_url')
                out['meta']['source_domain'] = info.get('source_domain')
        merged.append(out)

    target = SRC_JSON if inplace else OUT_JSON
    target.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Wrote merged dataset to: {target} ({len(merged)} records)")


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--inplace', action='store_true', help='Overwrite the base JSON directly')
    args = ap.parse_args()
    main(inplace=args.inplace)

import json
import os
import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

import requests
from bs4 import BeautifulSoup as BS

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / 'data' / 'vietnam_recipes_1000_enhanced.json'
SCRAPED_DIR = BASE_DIR / 'data' / 'scraped'
SCRAPED_SUMMARY = BASE_DIR / 'data' / 'scraped_steps.json'

ALLOWED_DOMAINS = [
    'dienmayxanh.com',
    'cooky.vn',
    'phunodaily.vn',
    'bepgiadinh.com',
    'seriouseats.com',
    'allrecipes.com',
]

UA = os.environ.get('SCRAPE_UA', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36')
SESSION = requests.Session()
SESSION.headers.update({'User-Agent': UA, 'Accept-Language': 'vi,en;q=0.8'})

BING_KEY = os.environ.get('BING_API_KEY')
BING_ENDPOINT = 'https://api.bing.microsoft.com/v7.0/search'


def normalize(s: str) -> str:
    s = (s or '').strip()
    return re.sub(r'\s+', ' ', s)


def search_urls(query: str, domains: List[str]) -> List[str]:
    results: List[str] = []
    if BING_KEY:
        # Use Bing Web Search API if available
        params = {'q': f"{query} site:({ ' OR '.join(domains) })", 'count': 10}
        resp = SESSION.get(BING_ENDPOINT, params=params, headers={'Ocp-Apim-Subscription-Key': BING_KEY}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        for w in data.get('webPages', {}).get('value', []):
            url = w.get('url')
            if url and any(d in url for d in domains):
                results.append(url)
        return results
    # Fallback: Bing HTML (no key). May be brittle but useful as placeholder.
    q = f"{query} site:{' OR site:'.join(domains)}"
    resp = SESSION.get('https://www.bing.com/search', params={'q': q}, timeout=20)
    if resp.status_code != 200:
        return results
    soup = BS(resp.text, 'html.parser')
    for li in soup.select('li.b_algo h2 a'):
        href = li.get('href')
        if href and any(d in href for d in domains):
            results.append(href)
    return results


# --- Extractors per domain ---

def extract_generic_steps(soup: BS) -> List[str]:
    # Try common patterns: ol/ul with li, or article paragraphs
    for sel in ['ol li', '.instructions li', '.recipe-instructions li', 'ul li']:
        items = [normalize(li.get_text(' ', strip=True)) for li in soup.select(sel)]
        items = [x for x in items if len(x) > 0]
        if len(items) >= 3:
            return items
    paras = [normalize(p.get_text(' ', strip=True)) for p in soup.select('article p')]
    paras = [x for x in paras if len(x) > 0]
    return paras[:10] if paras else []


def extract_allrecipes(soup: BS) -> List[str]:
    items = [normalize(li.get_text(' ', strip=True)) for li in soup.select('ol.instructions-section li')]  # new layout
    items = [x for x in items if x]
    if len(items) >= 3:
        return items
    return extract_generic_steps(soup)


def extract_seriouseats(soup: BS) -> List[str]:
    items = [normalize(p.get_text(' ', strip=True)) for p in soup.select('ol li, .structured-project__steps li, .comp-section p')]
    items = [x for x in items if x]
    if len(items) >= 3:
        return items[:15]
    return extract_generic_steps(soup)


def extract_cooky(soup: BS) -> List[str]:
    items = [normalize(li.get_text(' ', strip=True)) for li in soup.select('.step-content li, .preparation__steps li, .recipe-steps li')]
    items = [x for x in items if x]
    return items or extract_generic_steps(soup)


def extract_dmx(soup: BS) -> List[str]:  # dienmayxanh
    items = [normalize(p.get_text(' ', strip=True)) for p in soup.select('.recipe-steps p, .step-content p, .content-news p')]
    items = [x for x in items if x]
    return items or extract_generic_steps(soup)


def extract_bgd(soup: BS) -> List[str]:  # bepgiaidinh
    items = [normalize(li.get_text(' ', strip=True)) for li in soup.select('.entry-content ol li, .entry-content ul li')]
    items = [x for x in items if x]
    return items or extract_generic_steps(soup)


def extract_phunodaily(soup: BS) -> List[str]:
    items = [normalize(p.get_text(' ', strip=True)) for p in soup.select('article p, .entry-content p')]
    items = [x for x in items if x]
    return items or extract_generic_steps(soup)


EXTRACTORS = {
    'allrecipes.com': extract_allrecipes,
    'seriouseats.com': extract_seriouseats,
    'cooky.vn': extract_cooky,
    'dienmayxanh.com': extract_dmx,
    'bepgiadinh.com': extract_bgd,
    'phunodaily.vn': extract_phunodaily,
}


def pick_extractor(url: str):
    for domain, fn in EXTRACTORS.items():
        if domain in url:
            return fn
    return extract_generic_steps


def scrape_for_dish(name: str) -> Dict[str, Any]:
    # Search
    urls = search_urls(name, ALLOWED_DOMAINS)
    best: Optional[Dict[str, Any]] = None
    for u in urls[:3]:  # try top-3
        try:
            r = SESSION.get(u, timeout=25)
            if r.status_code != 200 or 'text/html' not in r.headers.get('Content-Type',''):
                continue
            soup = BS(r.text, 'html.parser')
            extractor = pick_extractor(u)
            steps = extractor(soup)
            if len(steps) < 3:
                continue
            candidate = {
                'ten_mon': name,
                'source_url': u,
                'steps': steps,
                'source_domain': next((d for d in ALLOWED_DOMAINS if d in u), ''),
            }
            best = candidate
            break
        except Exception:
            continue
        finally:
            time.sleep(1.0)  # polite rate limit
    return best or {'ten_mon': name, 'steps': []}


def main():
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCRAPED_DIR.mkdir(parents=True, exist_ok=True)

    data = json.loads(DATA_PATH.read_text(encoding='utf-8')) if DATA_PATH.exists() else []

    results: Dict[str, Any] = {}
    for i, rec in enumerate(data, start=1):
        name = rec.get('ten_mon') or f'mon_{i}'
        info = scrape_for_dish(name)
        results[name] = info
        # write per item snapshot
        (SCRAPED_DIR / f"{i:04d}.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
        if i % 20 == 0:
            SCRAPED_SUMMARY.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"Scraped {i}/{len(data)} ...")

    SCRAPED_SUMMARY.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Saved scraped results: {SCRAPED_SUMMARY}")


if __name__ == '__main__':
    main()

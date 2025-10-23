"""Quick test: verify Pillow import and dataset JSON load."""
import json
from pathlib import Path

try:
    from PIL import Image
    print('Pillow import: OK')
except Exception as e:
    print('Pillow import: FAILED', e)

p = Path(__file__).resolve().parent / 'data' / 'vietnam_recipes_1000.json'
print('Checking dataset path:', p)
if p.exists():
    try:
        with p.open('r', encoding='utf-8') as f:
            data = json.load(f)
        print('Dataset loaded, entries =', len(data))
    except Exception as e:
        print('Failed to read dataset:', e)
else:
    print('Dataset not found at', p)

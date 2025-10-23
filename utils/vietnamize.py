# utils/vietnamize.py
# Simple glossary-based Vietnamization helpers for recipe dataset.
# This is rule-based and safe offline. Expand the GLOSSARY as needed.

from typing import List, Dict
import re
import pandas as pd

# Basic glossary for common ingredients/terms. Extend per project needs.
GLOSSARY = {
    # ingredients
    "egg": "trứng",
    "eggs": "trứng",
    "tomato": "cà chua",
    "tomatoes": "cà chua",
    "scallion": "hành lá",
    "green onion": "hành lá",
    "onion": "hành tây",
    "garlic": "tỏi",
    "chicken breast": "ức gà",
    "chicken": "gà",
    "beef": "bò",
    "pork": "heo",
    "shrimp": "tôm",
    "rice": "cơm",
    "noodle": "mì",
    "noodles": "mì",
    "bread": "bánh mì",
    "butter": "bơ",
    "salt": "muối",
    "sugar": "đường",
    "pepper": "tiêu",
    "fish sauce": "nước mắm",
    "soy sauce": "xì dầu",
    # actions / general terms
    "mix": "trộn",
    "stir": "khuấy",
    "boil": "luộc",
    "fry": "chiên",
    "saute": "xào",
    "bake": "nướng",
    "grill": "nướng",
}

_word_re = re.compile(r"[A-Za-z][A-Za-z\-']+")


def _translate_text_en_vi(text: str) -> str:
    if not isinstance(text, str) or not text:
        return text or ""
    # lowercase for matching but preserve case loosely by replacing words only
    def repl(m):
        w = m.group(0)
        lw = w.lower()
        return GLOSSARY.get(lw, w)
    return _word_re.sub(repl, text)


def vietnamize_ingredients(ings: List[str]) -> List[str]:
    if not isinstance(ings, list):
        return []
    return [_translate_text_en_vi(str(i)) for i in ings]


def vietnamize_steps(steps_text: str) -> str:
    # steps is a single string with newlines
    lines = str(steps_text or "").split("\n")
    return "\n".join(_translate_text_en_vi(line) for line in lines)


def vietnamize_name(name: str) -> str:
    return _translate_text_en_vi(str(name or ""))


def vietnamize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Return a vietnamized copy of the unified recipe DataFrame.
    Expects columns: name, ingredients_list, steps.
    """
    if df is None or df.empty:
        return df
    out = df.copy()
    if 'name' in out.columns:
        out['name'] = out['name'].apply(vietnamize_name)
    if 'ingredients_list' in out.columns:
        out['ingredients_list'] = out['ingredients_list'].apply(vietnamize_ingredients)
    if 'steps' in out.columns:
        out['steps'] = out['steps'].apply(vietnamize_steps)
    return out


def _get_translator(provider: str):
    provider = (provider or 'google').lower()
    # deep-translator and other online translators removed to enforce offline-only usage.
    raise RuntimeError("Online translation functions have been removed. Use offline vietnamize_* helpers.")


# vietnamize_dataframe_deep removed to prevent any online calls. Use offline helpers above.

import unicodedata


def normalize_text(text: str) -> str:
    """Chuẩn hóa: bỏ dấu, lowercase."""
    text = text.lower()
    text = unicodedata.normalize('NFD', text)
    text = ''.join(ch for ch in text if unicodedata.category(ch) != 'Mn')
    return text.strip()


def preprocess_ingredients(ingredients):
    return [normalize_text(i) for i in ingredients]

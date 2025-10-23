# models/matcher.py
from typing import List, Dict
import math


def score_by_match(user_ings: List[str], recipe_ings: List[str]) -> Dict:
    """
    Trả về score và danh sách nguyên liệu khớp / thiếu.
    Score = matched_count / len(recipe_ings) (cho bias những món ít nguyên liệu)
    """
    u = set([x.strip().lower() for x in user_ings if x.strip()])
    r = set([x.strip().lower() for x in recipe_ings if x.strip()])

    matched = sorted(list(u & r))
    missing = sorted(list(r - u))
    if len(r) == 0:
        score = 0.0
    else:
        score = len(matched) / len(r)
    # thêm một điều chỉnh nhỏ: thưởng nếu người có nhiều nguyên liệu (coverage)
    # final_score = score * (1 - 0.2*len(missing))  # simple penalty (commented out for clarity)
    return {
        "matched": matched,
        "missing": missing,
        "score": round(score, 4)
    }


def rank_recipes(user_ings: List[str], recipes_df, topk=10):
    """
    Trả về danh sách recipe với điểm, sắp xếp theo score desc, rồi theo ít missing.
    """
    results = []
    for _, row in recipes_df.iterrows():
        r = score_by_match(user_ings, row['ingredients_list'])
        results.append({
            "id": row['id'],
            "name": row['name'],
            "ingredients": row['ingredients_list'],
            "matched": r['matched'],
            "missing": r['missing'],
            "score": r['score'],
            "time_minutes": row.get('time_minutes', None),
            "cuisine": row.get('cuisine', '')
        })
    # sort: score desc, then fewest missing, then shorter time
    results_sorted = sorted(results, key=lambda x: (-x['score'], len(x['missing']), x.get('time_minutes') or 999))
    return results_sorted[:topk]

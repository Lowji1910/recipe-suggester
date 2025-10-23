import json
from utils.preprocess import preprocess_ingredients


def load_recipes(path='data/recipes.json'):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def recommend_dishes(user_ingredients, recipes, top_n=5):
    user_ingredients = preprocess_ingredients(user_ingredients)
    recommendations = []

    for recipe in recipes:
        ing = preprocess_ingredients(recipe['nguyen_lieu'])
        match_count = sum(1 for i in user_ingredients if i in ing)
        score = match_count / len(ing)
        recommendations.append((recipe, score))

    recommendations.sort(key=lambda x: x[1], reverse=True)
    return [r[0] for r in recommendations[:top_n] if r[1] > 0]

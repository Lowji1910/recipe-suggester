# utils/data_loader.py
import os
import pandas as pd
from utils.vietnamize import vietnamize_dataframe, vietnamize_dataframe_deep

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CSV_PATH = os.path.join(BASE_DIR, 'data', 'recipes.csv')
EPI_PATH = os.path.join(BASE_DIR, 'data', 'epi_r.csv')
JSON_PATH = os.path.join(BASE_DIR, 'data', 'full_format_recipes.json')


def load_recipes(vietnamize: bool = False, save_vietnamized_to: str | None = None,
                 method: str = 'rule', provider: str = 'google'):
    """Load unified recipe dataset prioritizing full_format_recipes.json and epi_r.csv.

    Priority:
      1) Merge JSON (primary) with EPI (metadata) when both exist.
      2) JSON only.
      3) EPI only.
      4) CSV fallback (demo dataset).

    Returns a DataFrame with columns:
      - id, name, ingredients_list, steps, time_minutes, cuisine
    """

    exists_json = os.path.exists(JSON_PATH)
    exists_epi = os.path.exists(EPI_PATH)

    def load_json_df():
        try:
            jdf = pd.read_json(JSON_PATH)
        except ValueError:
            jdf = pd.read_json(JSON_PATH, lines=True)
        jdf['name'] = jdf.get('title', '')
        def norm_list(x):
            try:
                return [str(i).strip().lower() for i in (x or []) if str(i).strip()]
            except Exception:
                return []
        jdf['ingredients_list'] = jdf.get('ingredients', []).apply(norm_list)
        jdf['steps'] = jdf.get('directions', []).apply(lambda s: '\n'.join(s) if isinstance(s, list) else (s or ''))
        jdf['time_minutes'] = None
        jdf['cuisine'] = ''
        return jdf

    def load_epi_df():
        edf = pd.read_csv(EPI_PATH)
        meta_cols = {'title', 'rating', 'calories', 'protein', 'fat', 'sodium'}
        # Keep meta for possible future use; tag columns are others
        tag_cols = [c for c in edf.columns if c not in meta_cols]
        def row_tags(row):
            tags = []
            for c in tag_cols:
                try:
                    v = row[c]
                    if pd.notna(v) and float(v) == 1.0:
                        tags.append(str(c).strip().lower())
                except Exception:
                    pass
            return tags
        edf['epi_tags'] = edf.apply(row_tags, axis=1)
        return edf

    if exists_json and exists_epi:
        jdf = load_json_df()
        edf = load_epi_df()
        # build join keys (casefold for robustness)
        jdf['_key'] = jdf['name'].astype(str).str.strip().str.casefold()
        edf['_key'] = edf['title'].astype(str).str.strip().str.casefold()
        merged = jdf.merge(edf[['_key', 'rating', 'calories', 'protein', 'fat', 'sodium', 'epi_tags']], on='_key', how='left')
        merged = merged.reset_index().rename(columns={'index': 'id'})
        out = merged.copy()
        # JSON provides ingredients/steps; EPI contributes metadata (not appended to ingredients to avoid noise)
        out['time_minutes'] = None
        out['cuisine'] = ''
        out = out[['id', 'name', 'ingredients_list', 'steps', 'time_minutes', 'cuisine']]
        if vietnamize:
            if (method or 'rule').lower() == 'deep':
                out = vietnamize_dataframe_deep(out, provider=provider)
            else:
                out = vietnamize_dataframe(out)
            if save_vietnamized_to:
                try:
                    if save_vietnamized_to.lower().endswith('.csv'):
                        out.to_csv(save_vietnamized_to, index=False)
                    elif save_vietnamized_to.lower().endswith('.parquet'):
                        out.to_parquet(save_vietnamized_to, index=False)
                    else:
                        out.to_csv(save_vietnamized_to + '.csv', index=False)
                except Exception:
                    pass
        return out

    if exists_json:
        jdf = load_json_df().reset_index().rename(columns={'index': 'id'})
        out = jdf[['id', 'name', 'ingredients_list', 'steps', 'time_minutes', 'cuisine']]
        if vietnamize:
            if (method or 'rule').lower() == 'deep':
                out = vietnamize_dataframe_deep(out, provider=provider)
            else:
                out = vietnamize_dataframe(out)
            if save_vietnamized_to:
                try:
                    if save_vietnamized_to.lower().endswith('.csv'):
                        out.to_csv(save_vietnamized_to, index=False)
                    elif save_vietnamized_to.lower().endswith('.parquet'):
                        out.to_parquet(save_vietnamized_to, index=False)
                    else:
                        out.to_csv(save_vietnamized_to + '.csv', index=False)
                except Exception:
                    pass
        return out

    if exists_epi:
        edf = load_epi_df()
        # Derive a minimal dataset from EPI if JSON missing
        df = edf.copy()
        df['ingredients_list'] = df['epi_tags']
        df['name'] = df['title']
        df['steps'] = ''
        df['time_minutes'] = None
        df['cuisine'] = ''
        df = df.reset_index().rename(columns={'index': 'id'})
        out = df[['id', 'name', 'ingredients_list', 'steps', 'time_minutes', 'cuisine']]
        if vietnamize:
            if (method or 'rule').lower() == 'deep':
                out = vietnamize_dataframe_deep(out, provider=provider)
            else:
                out = vietnamize_dataframe(out)
            if save_vietnamized_to:
                try:
                    if save_vietnamized_to.lower().endswith('.csv'):
                        out.to_csv(save_vietnamized_to, index=False)
                    elif save_vietnamized_to.lower().endswith('.parquet'):
                        out.to_parquet(save_vietnamized_to, index=False)
                    else:
                        out.to_csv(save_vietnamized_to + '.csv', index=False)
                except Exception:
                    pass
        return out

    if os.path.exists(CSV_PATH):
        df = pd.read_csv(CSV_PATH)
        def parse_ings(ing_str):
            try:
                items = [i.strip().lower() for i in str(ing_str).split(';') if i.strip()]
                return items
            except Exception:
                return []
        df['ingredients_list'] = df['ingredients'].apply(parse_ings)
        if 'steps' not in df.columns:
            df['steps'] = ''
        if 'time_minutes' not in df.columns:
            df['time_minutes'] = None
        if 'cuisine' not in df.columns:
            df['cuisine'] = ''
        if 'name' not in df.columns and 'title' in df.columns:
            df = df.rename(columns={'title': 'name'})
        if 'id' not in df.columns:
            df = df.reset_index().rename(columns={'index': 'id'})
        out = df[['id', 'name', 'ingredients_list', 'steps', 'time_minutes', 'cuisine']]
        if vietnamize:
            if (method or 'rule').lower() == 'deep':
                out = vietnamize_dataframe_deep(out, provider=provider)
            else:
                out = vietnamize_dataframe(out)
            if save_vietnamized_to:
                try:
                    if save_vietnamized_to.lower().endswith('.csv'):
                        out.to_csv(save_vietnamized_to, index=False)
                    elif save_vietnamized_to.lower().endswith('.parquet'):
                        out.to_parquet(save_vietnamized_to, index=False)
                    else:
                        out.to_csv(save_vietnamized_to + '.csv', index=False)
                except Exception:
                    pass
        return out

    # Fallback: empty DataFrame
    return pd.DataFrame(columns=['id', 'name', 'ingredients_list', 'steps', 'time_minutes', 'cuisine'])

import datetime
from bs4 import BeautifulSoup as bs
import abc


# NOTE: This module previously fetched web pages using urllib.urlopen.
# That online functionality has been removed to enforce offline-only usage.
# The Recipe classes now accept either a BeautifulSoup object or raw HTML
# as input; they will NOT fetch URLs.


class Recipe:
    """Abstract base for recipes. Accepts a BeautifulSoup object or raw HTML string.

    Important: passing a URL string is NOT supported. If you pass a string it
    must contain HTML (starts with '<').
    """

    __metaclass__ = abc.ABCMeta
    title = ''
    date = ''
    desc = ''
    ingredients = []
    directions = []
    categories = []

    @abc.abstractstaticmethod
    def get_title(self, page):
        pass

    @abc.abstractstaticmethod
    def get_ingredients(self, page):
        pass

    @abc.abstractstaticmethod
    def get_directions(self, page):
        pass

    @abc.abstractstaticmethod
    def get_categories(self, page):
        pass

    @abc.abstractstaticmethod
    def get_date(self, page):
        pass

    @abc.abstractstaticmethod
    def get_desc(self, page):
        pass

    def build_recipie(self, page):
        self.title = self.get_title(page)
        self.ingredients = self.get_ingredients(page)
        self.directions = self.get_directions(page)
        self.categories = self.get_categories(page)
        self.date = self.get_date(page)
        self.desc = self.get_desc(page)

    def __init__(self, page):
        # page may be a BeautifulSoup object or raw HTML string
        if hasattr(page, 'find'):
            soup = page
        elif isinstance(page, str):
            # only accept raw HTML strings (no network fetching)
            if page.strip().startswith('<'):
                soup = bs(page, 'html.parser')
            else:
                raise RuntimeError(
                    "Online fetching removed: recipe.py no longer accepts URLs. "
                    "Pass raw HTML (string) or a BeautifulSoup object instead.")
        else:
            raise TypeError('page must be a BeautifulSoup object or raw HTML string')

        try:
            self.build_recipie(soup)
        except Exception as x:
            # keep failure visible but do not attempt any network calls
            print(f'Could not build recipe from provided page object: {x}')


class FN_Recipe(Recipe):
    def get_title(self, page):
        return page.find('div', {'class': 'tier-3 title'}).text.encode('utf-8').strip()

    def get_ingredients(self, page):
        return [i.text.encode('utf-8').strip() for i in
                page.find_all('div', {'class': 'ingredients'})[0].find_all('li')]

    def get_directions(self, page):
        return [i.text.encode('utf-8').strip() for i in
                page.find_all('ul', {'class': 'recipe-directions-list'})[0].find_all('li')]

    def get_categories(self, page):
        return [i.text.encode('utf-8').strip() for i in page.find_all('ul', {'class': 'categories'})[0].find_all('li')]

    def get_date(self, page):
        try:
            page_s = str(page)
            return page_s[page_s.index('OrigPubDate') + 14:page_s.index('OrigPubDate') + 24]
        except:
            return ''

    def get_desc(self, page):
        return [dd['content'] for dd in page.find_all('meta', {'itemprop': 'description'})][-1].encode('utf-8').strip()


# No scripting needed
class EP_Recipe(Recipe):
    rating = None
    calories = None
    sodium = None
    fat = None
    protein = None

    def get_date(self, page):
        try:
            return page.find('meta', {'itemprop': 'datePublished'})['content']
        except:
            return None

    def get_desc(self, page):
        try:
            return page.find('div', {'itemprop': 'description'}).find('p').text
        except:
            return None

    def get_directions(self, page):
        return [i.text.strip() for i in page.find_all('li', {'class': "preparation-step"})]

    def get_ingredients(self, page):
        return [i.text.strip() for i in page.find_all('li', {'itemprop': "ingredients"})]

    def get_categories(self, page):
        return [i.text for i in page.find_all('dt', {'itemprop': "recipeCategory"})]

    def get_title(self, page):
        return page.find('h1', {'itemprop': 'name'}).text

    def get_rating(self, page):
        try:
            return float(page.find_all('span', {'class': 'rating'})[-1].text.split('/')[0]) * 5 / 4
        except:
            return None

    def build_recipie(self, page):
        super(EP_Recipe, self).build_recipie(page)
        self.rating = self.get_rating(page)
        self.calories = self.get_calories(page)
        self.sodium = self.get_sodium(page)
        self.fat = self.get_fat(page)
        self.protein = self.get_protein(page)

    def get_calories(self, page):
        try:
            return float(page.find('span', {'class': 'nutri-data', 'itemprop': 'calories'}).text)
        except:
            return None

    def get_sodium(self, page):
        try:
            return float(page.find('span', {'class': 'nutri-data', 'itemprop': 'sodiumContent'}).text.split(' ')[0])
        except:
            return None

    def get_fat(self, page):
        try:
            return float(page.find('span', {'class': 'nutri-data', 'itemprop': 'fatContent'}).text.split(' ')[0])
        except:
            return None

    def get_protein(self, page):
        try:
            return float(page.find('span', {'class': 'nutri-data', 'itemprop': 'proteinContent'}).text.split(' ')[0])
        except:
            return None


if __name__ == '__main__':
    # offline helper: if you have a local pickle of recipes, convert to JSON
    import pickle
    import json

    try:
        data = pickle.load(open('epi_recipes.final', 'rb'))
    except FileNotFoundError:
        print('epi_recipes.final not found; no conversion performed (offline-only).')
    else:
        ar = []
        for i in data:
            ar.append(i.__dict__)
        pickle.dump(ar, open('epi_recipe_dict_form.dict', 'wb'))
        with open('result.json', 'w', encoding='utf-8') as fp:
            json.dump(ar, fp, ensure_ascii=False, indent=2)


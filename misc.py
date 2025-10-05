from random import random, choice, shuffle
import json
import re

def generate_syllable():
    vowels = "aeiou"
    consonants = list("bdfghjklmnprstvwyz") + ["ch", "sh"]
    finals = list("pbtdkgmn") + ["ng"]

    final = random() < 0.5
    consonant = random() < 0.75
    new = choice(vowels)
    if final:
        new += choice(finals) 
    if consonant:
        new = choice(consonants) + new
    return new

def list_emojis():
    emojis = json.load(open("emojis.json"))
    ls = []
    for key in ['nature', 'food', 'activity', 'travel', 'objects']:
        ls += [i["surrogates"] for i in emojis[key]]
    ls = [emoji for emoji in ls if emoji not in "👍👎✅❌"]
    return ls

def generate_syllables(n=5):
    ls = []
    while len(ls) < n:
        ls.append(generate_syllable())
    return ls

def emoji_deck():
    emojis = list_emojis()
    shuffle(emojis)
    return emojis

def alphanumeric_string(n=10, check=lambda x: True):
    string = ""
    chars = "0123456789qwertyuiopasdfghjklzxcvbnm"
    for _ in range(n):
        string += choice(chars)
    if not check(string):
        return alphanumeric_string(n, check)
    return string

def load_json(filename="data.json"):
    with open(filename, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

def fetch_data(keys, filename="data.json"):
    # load json file
    data = load_json(filename)

    d = data
    for key in keys:
        if key not in d:
            raise KeyError(keys)   # or raise KeyError if you want stricter behavior
        d = d[key]

    return d

def update_data(keys, new_value, filename="data.json"):
    # load json file
    data = load_json(filename)

    # navigate to the nested dict except last key
    d = data
    for key in keys[:-1]:
        if key not in d:
            d[key] = {}  # create nested dicts if missing
        d = d[key]

    # set the last key to new_value
    d[keys[-1]] = new_value

    # save back to file
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def tokenize(text, allowed_emoji_set):
    tokens = []
    current = ""

    for char in text:
        if char in allowed_emoji_set:
            if current:
                tokens.append(current)
                current = ""
            tokens.append(char)
        elif char in "*_.,?!:\n ":
            if current:
                tokens.append(current)
                current = ""
        else:
            current += char

    if current:
        tokens.append(current)

    return tokens

def validate_message(text: str, game: str):
    data = load_json("data.json")
    game_data = data["games"][game]

    syllables = game_data["syllables"]["revealed"]
    syllable_re = re.compile(rf"^(?:{'|'.join(syllables)})+$", re.IGNORECASE)

    allowed_emoji_set = set(game_data["emojis"]["creation"] + game_data["emojis"]["communication"] + list("👍👎✅❌"))

    for word in tokenize(text, allowed_emoji_set):
        if all(ch in allowed_emoji_set for ch in word):
            continue
        cleaned = word.strip("*_.,?!:\n")
        if cleaned == "":
            continue
        if not syllable_re.match(cleaned):
            return False 
    return True  # ✅ everything passed

def format_duration(seconds: int) -> str:
    units = [
        ('d', 86400),
        ('h', 3600),
        ('m', 60),
        ('s', 1)
    ]

    parts = []
    for suffix, length in units:
        value, seconds = divmod(seconds, length)
        parts.append((suffix, value))

    while parts and parts[0][1] == 0:
        parts.pop(0)
    while parts and parts[-1][1] == 0:
        parts.pop()

    return ''.join(f"{value}{suffix}" for suffix, value in parts)

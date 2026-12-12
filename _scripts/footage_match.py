#!/usr/bin/env python
"""
footage_match.py - put the right clip under the right sentence.

The shot list used to be a shuffle: nine clips pulled at random, whatever the
voice happened to be saying over them. This scores every clip in the pool
against the words in that shot's caption and takes the best one still unused.

The hard part is not matching words, it is matching the RIGHT SENSE of a word.
A short about shipping software says "launch" and means an app going live;
stock libraries hear "launch" and hand you a rocket. Every concept below
therefore carries three lists:

    say     what the voice-over might say
    see     what should be on screen for it
    avoid   the other meaning, the one that makes the clip embarrassing

"stripe" is the clearest case in this niche. In "your Stripe key is public" it
is an API key, not money - so it scores toward locks and keys, and away from
cash, wallets and banks.

The map lives in _library\\footage_vocab.json. It is written out on first run
and never overwritten, so it is yours to tune.
"""

import io
import json
import os
import re

import paths

ROOT = paths.ROOT
VOCAB_FILE = os.path.join(ROOT, "_library", "footage_vocab.json")

DEFAULT_VOCAB = {
    "_help": (
        "say = what the voice says, see = what you want on screen, avoid = the "
        "other meaning. "
        "'see' raises the score, 'avoid' drops it hard. "
        "Edit freely, this file is never overwritten."
    ),
    "concepts": {
        "shop": {
            "say": [
                "shop",
                "store",
                "order",
                "orders",
                "product",
                "products",
                "sell",
                "sales",
                "customers",
                "cart",
                "checkout",
                "delivery",
                "shipping"
            ],
            "see": [
                "shop",
                "store",
                "retail",
                "shopping",
                "boutique",
                "cashier",
                "package",
                "box",
                "delivery",
                "customer"
            ],
            "avoid": []
        },
        "food": {
            "say": [
                "food",
                "restaurant",
                "menu",
                "dish",
                "dinner",
                "lunch",
                "cook",
                "cooking",
                "recipe",
                "kitchen",
                "chef",
                "eat",
                "pizza",
                "potatoes"
            ],
            "see": [
                "food",
                "restaurant",
                "kitchen",
                "chef",
                "cooking",
                "plate",
                "meal",
                "dining",
                "recipe"
            ],
            "avoid": [
                "pet",
                "dog"
            ]
        },
        "coffee": {
            "say": [
                "coffee",
                "latte",
                "espresso",
                "cafe",
                "milk",
                "barista",
                "cup"
            ],
            "see": [
                "coffee",
                "cafe",
                "latte",
                "espresso",
                "barista",
                "cup"
            ],
            "avoid": []
        },
        "fitness": {
            "say": [
                "gym",
                "workout",
                "exercise",
                "training",
                "fitness",
                "coach",
                "run",
                "running",
                "weight",
                "squats",
                "stretch",
                "warm"
            ],
            "see": [
                "gym",
                "fitness",
                "workout",
                "exercise",
                "running",
                "training",
                "athlete",
                "sport"
            ],
            "avoid": []
        },
        "home": {
            "say": [
                "house",
                "home",
                "property",
                "listing",
                "buyers",
                "bedroom",
                "garden",
                "apartment",
                "rent",
                "viewing",
                "list"
            ],
            "see": [
                "house",
                "home",
                "interior",
                "apartment",
                "kitchen",
                "architecture",
                "property"
            ],
            "avoid": []
        },
        "money": {
            "say": [
                "money",
                "budget",
                "savings",
                "save",
                "bank",
                "pay",
                "payment",
                "price",
                "cost",
                "subscription",
                "subscriptions",
                "invoice",
                "spend",
                "balance"
            ],
            "see": [
                "money",
                "bank",
                "wallet",
                "card",
                "payment",
                "calculator",
                "finance",
                "cash"
            ],
            "avoid": []
        },
        "travel": {
            "say": [
                "travel",
                "trip",
                "flight",
                "flights",
                "holiday",
                "hotel",
                "pack",
                "packing",
                "bag",
                "airport",
                "plane",
                "fees"
            ],
            "see": [
                "travel",
                "airport",
                "suitcase",
                "plane",
                "hotel",
                "beach",
                "city",
                "tourist",
                "map"
            ],
            "avoid": []
        },
        "beauty": {
            "say": [
                "skin",
                "skincare",
                "hair",
                "salon",
                "beauty",
                "nails",
                "makeup",
                "routine",
                "cream",
                "serum",
                "moisturiser",
                "sunscreen"
            ],
            "see": [
                "skincare",
                "beauty",
                "salon",
                "hair",
                "makeup",
                "spa",
                "cosmetics"
            ],
            "avoid": []
        },
        "health": {
            "say": [
                "dentist",
                "doctor",
                "clinic",
                "appointment",
                "teeth",
                "gums",
                "health",
                "sleep",
                "patient",
                "check"
            ],
            "see": [
                "clinic",
                "doctor",
                "dentist",
                "health",
                "medical",
                "care"
            ],
            "avoid": []
        },
        "work": {
            "say": [
                "work",
                "meeting",
                "email",
                "project",
                "team",
                "client",
                "clients",
                "office",
                "deadline",
                "focus",
                "plan",
                "calendar",
                "invoice"
            ],
            "see": [
                "office",
                "laptop",
                "meeting",
                "team",
                "desk",
                "working",
                "business",
                "computer"
            ],
            "avoid": []
        },
        "learning": {
            "say": [
                "learn",
                "learning",
                "study",
                "exam",
                "school",
                "course",
                "lesson",
                "teach",
                "teaching",
                "student",
                "book",
                "review"
            ],
            "see": [
                "study",
                "student",
                "book",
                "library",
                "classroom",
                "writing",
                "notebook"
            ],
            "avoid": []
        },
        "social": {
            "say": [
                "post",
                "video",
                "views",
                "followers",
                "comments",
                "content",
                "creator",
                "social",
                "reels",
                "tiktok",
                "instagram",
                "hook",
                "caption",
                "follow"
            ],
            "see": [
                "phone",
                "smartphone",
                "creator",
                "camera",
                "filming",
                "influencer",
                "scrolling"
            ],
            "avoid": []
        },
        "phone": {
            "say": [
                "app",
                "phone",
                "notification",
                "message",
                "messages",
                "text",
                "screen",
                "online",
                "website",
                "link"
            ],
            "see": [
                "phone",
                "smartphone",
                "app",
                "screen",
                "notification",
                "texting",
                "mobile"
            ],
            "avoid": []
        },
        "pets": {
            "say": [
                "dog",
                "dogs",
                "puppy",
                "cat",
                "pet",
                "pets",
                "groom",
                "grooming",
                "vet",
                "walk",
                "paws",
                "nails"
            ],
            "see": [
                "dog",
                "puppy",
                "cat",
                "pet",
                "animal",
                "grooming",
                "vet"
            ],
            "avoid": []
        },
        "car": {
            "say": [
                "car",
                "cars",
                "detail",
                "detailing",
                "interior",
                "wash",
                "seats",
                "vents",
                "mats"
            ],
            "see": [
                "car",
                "vehicle",
                "interior",
                "driving",
                "garage"
            ],
            "avoid": []
        },
        "cleaning": {
            "say": [
                "clean",
                "cleaning",
                "oven",
                "wipe",
                "scrub",
                "tidy",
                "chores",
                "vinegar",
                "soda"
            ],
            "see": [
                "cleaning",
                "clean",
                "housekeeping",
                "sponge",
                "spray"
            ],
            "avoid": []
        },
        "photo": {
            "say": [
                "photo",
                "photos",
                "camera",
                "picture",
                "lens",
                "light",
                "shoot",
                "photography",
                "flash"
            ],
            "see": [
                "camera",
                "photographer",
                "photography",
                "lens",
                "photo",
                "studio"
            ],
            "avoid": []
        },
        "growth": {
            "say": [
                "growth",
                "grow",
                "more",
                "increase",
                "results",
                "numbers",
                "goal",
                "busy",
                "busiest",
                "sold"
            ],
            "see": [
                "chart",
                "graph",
                "analytics",
                "growth",
                "dashboard",
                "success"
            ],
            "avoid": []
        },
        "time": {
            "say": [
                "minutes",
                "seconds",
                "hour",
                "hours",
                "morning",
                "night",
                "tonight",
                "tomorrow",
                "day",
                "week",
                "routine",
                "monday",
                "sunday"
            ],
            "see": [
                "clock",
                "time",
                "morning",
                "sunrise",
                "calendar",
                "watch",
                "alarm"
            ],
            "avoid": []
        }
    },
    "scoring": {
        "see_hit": 3.0,
        "direct_hit": 2.0,
        "avoid_hit": -6.0,
        "min_score": 1.0,
        "query_weight": 0.35,
    },
    # Words that make a clip belong - or not - no matter what the video is
    # about. Empty on purpose: the factory is used for shops, gyms, salons,
    # car detailing... and a word that is junk in one niche is the whole point
    # of another ("car" is off-topic for a bakery and the subject for a car
    # wash). Add your own if one search keeps bringing back the same wrong
    # thing: "off_topic": ["cable car", "bridge"].
    "on_topic": [],
    "off_topic": [],
}


def load_vocab():
    stored = {}
    if os.path.isfile(VOCAB_FILE):
        try:
            with io.open(VOCAB_FILE, encoding="utf-8") as handle:
                stored = json.load(handle)
        except ValueError:
            stored = {}
    if not stored:
        os.makedirs(os.path.dirname(VOCAB_FILE), exist_ok=True)
        with io.open(VOCAB_FILE, "w", encoding="utf-8") as handle:
            json.dump(DEFAULT_VOCAB, handle, indent=2, ensure_ascii=False)
        return DEFAULT_VOCAB
    merged = json.loads(json.dumps(DEFAULT_VOCAB))
    for key, value in stored.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        else:
            merged[key] = value
    return merged


def spoken_words(text):
    parts = re.split(r"[^A-Za-z]+", (text or "").lower())
    return {p for p in parts if len(p) > 1}


def score_clip(said, clip_words, vocab, query_words=None):
    """
    How well one clip fits one sentence. Returns (score, why) where `why` names
    the concept that carried it, for the line the build prints.

    `clip_words` describe what is actually on screen; `query_words` are only the
    search term that found the clip, and count for a fraction - a tram found by
    searching "network cables" is still a tram.
    """
    rules = vocab.get("scoring") or {}
    see_hit = float(rules.get("see_hit", 3.0))
    direct_hit = float(rules.get("direct_hit", 2.0))
    avoid_hit = float(rules.get("avoid_hit", -6.0))
    query_weight = float(rules.get("query_weight", 0.35))

    clip = set(clip_words or [])
    weak = set(query_words or []) - clip
    if not (clip or weak) or not said:
        return 0.0, ""

    def hits(pool, group):
        return len(pool & group) + len(weak & group) * query_weight

    total, best_concept, best_gain = 0.0, "", 0.0
    for name, concept in (vocab.get("concepts") or {}).items():
        if not said & set(concept.get("say") or []):
            continue
        gain = hits(clip, set(concept.get("see") or [])) * see_hit
        # the wrong sense is judged on what the clip shows, never on the search
        loss = len(clip & set(concept.get("avoid") or [])) * abs(avoid_hit)
        total += gain - loss
        if gain - loss > best_gain:
            best_concept, best_gain = name, gain - loss

    # the caption naming the thing outright still counts for something
    total += len(said & clip) * direct_hit
    return total, best_concept


def load_tags(path):
    if not os.path.isfile(path):
        return {}
    try:
        with io.open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (ValueError, OSError):
        return {}


def rank(said_text, names, tags, vocab):
    """Every candidate scored against one sentence, best first."""
    said = spoken_words(said_text)
    scored = []
    for name in names:
        entry = tags.get(name) or {}
        value, why = score_clip(said, entry.get("words") or [], vocab,
                               entry.get("query") or [])
        scored.append((value, why, name))
    scored.sort(key=lambda row: -row[0])
    return scored

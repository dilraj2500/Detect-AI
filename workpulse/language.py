"""Small, deterministic language helpers for local assistant responses."""
from __future__ import annotations

import re


HINGLISH_MARKERS = {
    "aaj", "abhi", "batao", "btao", "hai", "hain", "hafte", "hua", "hui",
    "kaam", "kaise", "kaun", "karna", "karo", "kya", "kyu", "kyon", "kis",
    "kitna", "kitni", "mujhe", "mujhey", "nahi", "nhi", "pehle", "pehley",
    "pura", "poora", "raha", "rahi", "unko", "uska", "iska", "isme",
}


def response_language(question: str) -> str:
    """Return the response style without relying on an external model."""
    if re.search(r"[\u0900-\u097f]", question):
        return "hindi"
    words = set(re.findall(r"[a-z]+", question.casefold()))
    return "hinglish" if words & HINGLISH_MARKERS else "english"


def no_records_message(language: str) -> str:
    messages = {
        "english": "Information is unavailable in the currently ingested records.",
        "hinglish": "Abhi ingested records mein is question ke liye information available nahi hai.",
        "hindi": "\u0905\u092d\u0940 \u0907\u0928\u094d\u091c\u0947\u0938\u094d\u091f \u0915\u093f\u090f \u0917\u090f \u0930\u093f\u0915\u0949\u0930\u094d\u0921 \u092e\u0947\u0902 \u0907\u0938 \u092a\u094d\u0930\u0936\u094d\u0928 \u0915\u0947 \u0932\u093f\u090f \u091c\u093e\u0928\u0915\u093e\u0930\u0940 \u0909\u092a\u0932\u092c\u094d\u0927 \u0928\u0939\u0940\u0902 \u0939\u0948\u0964",
    }
    return messages[language]

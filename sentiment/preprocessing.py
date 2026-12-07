"""Chuẩn hóa và tách từ tiếng Việt cho huấn luyện lẫn dự đoán."""
import html
import re
import unicodedata

from pyvi import ViTokenizer

HIDDEN = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
HTML = re.compile(r"<[^>]+>")
URL = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
REPEAT = re.compile(r"([^\W\d_])\1{2,}", re.UNICODE)
PUNCT = re.compile(r"[^\w\s]")
TEENCODE = {
    "ko": "không", "k": "không", "hok": "không", "hong": "không",
    "dc": "được", "đc": "được", "cx": "cũng", "sp": "sản phẩm",
    "vs": "với", "j": "gì", "ntn": "như thế nào", "mik": "mình",
    "mk": "mình", "thik": "thích", "wa": "quá",
}


def preprocess(text: str) -> str:
    text = unicodedata.normalize("NFC", html.unescape(text))
    text = HIDDEN.sub("", text)
    text = HTML.sub(" ", text)
    text = URL.sub(" ", text)
    text = REPEAT.sub(r"\1", text.lower())
    normalized = " ".join(TEENCODE.get(word, word) for word in PUNCT.sub(" ", text).split())
    return ViTokenizer.tokenize(normalized) if normalized else ""

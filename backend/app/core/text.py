import re
import unicodedata


def folded(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    return "".join(character for character in normalized if not unicodedata.combining(character))


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", folded(text))


def slug_base(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", folded(text)).strip("-")
    return slug[:58].rstrip("-") or fallback

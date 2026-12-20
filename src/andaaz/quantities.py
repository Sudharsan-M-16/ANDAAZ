"""Only complete measured clauses can supply numeric recipe facts."""

import re
import unicodedata
from collections.abc import Iterator
from fractions import Fraction

from andaaz.v1 import Amount, Segment


# Distinct units stay distinct even when they look similar. No scale conversions.
def _names(rows: dict[str, str]) -> dict[str, str]:
    return {
        unicodedata.normalize("NFC", t): k for k, line in rows.items() for t in [k, *line.split()]
    }


UNITS = _names(
    {
        "spoon": "spoons கரண்டி ஸ்பூன் karandi चम्मच chamach chammach",
        "teaspoon": "teaspoons tsp தேக்கரண்டி டீஸ்பூன்",
        "tablespoon": "tablespoons tbsp மேசைக்கரண்டி",
        "cup": "cups கப் kap कप",
        "glass": "glasses டம்ளர் tumbler गिलास gilaas",
        "bowl": "bowls கிண்ணம் katori कटोरी",
        "gram": "grams g கிராம் ग्राम",
        "kg": "kilo kilogram kilograms கிலோ किलो",
        "ml": "millilitre millilitres milliliter milliliters",
        "litre": "litres liter liters லிட்டர் लीटर",
    }
)
INGREDIENTS = _names(
    {
        "ghee": "நெய் nei ney घी",
        "milk": "பால் paal दूध doodh",
        "sugar": "சர்க்கரை sakkarai சீனி seeni चीनी chini",
        "jaggery": "வெல்லம் vellam गुड़ gud gur",
        "carrot": "carrots கேரட் गाजर gajar",
        "salt": "உப்பு uppu नमक namak",
        "oil": "எண்ணெய் ennai तेल tel",
        "cardamom": "ஏலக்காய் elakkai इलायची elaichi",
        "rice": "அரிசி arisi चावल chawal",
        "lentil": "lentils dal பருப்பு paruppu दाल daal",
        "water": "தண்ணீர் thanni neer पानी paani",
        "mustard": "கடுகு kadugu राई rai",
        "flour": "மாவு maavu आटा atta",
        "butter": "வெண்ணெய் मक्खन",
        "garlic": "பூண்டு लहसुन",
        "pepper": "மிளகு",
    }
)
NUMBERS = _names(
    {
        "0.25": "quarter கால் kaal पाव paav ¼",
        "0.5": "half அரை arai आधा आधी aadha aadhi ½",
        "1": "one ஒரு ஒன்று oru onnu ondru एक ek",
        "1.5": "ஒன்றரை ondrai ondrarai डेढ़ dedh",
        "2": "two இரண்டு ரெண்டு irandu rendu दो do",
        "2.5": "இரண்டரை rendarai ढाई dhai",
        "3": "three மூன்று moonu moondru तीन teen",
        "4": "four நான்கு naalu naangu चार chaar",
        "5": "five ஐந்து anju aindhu पाँच पांच paanch",
        "6": "six ஆறு aaru छह chhe",
        "7": "seven ஏழு ezhu सात saat",
        "8": "eight எட்டு ettu आठ aath",
        "9": "nine ஒன்பது onbadhu नौ nau",
        "10": "ten பத்து pathu दस das",
        "11": "eleven",
        "12": "twelve",
    }
)
LEADS = {"add", "pour", "put", "take", "use", "measure", "mix", "combine"}
ENDS = {
    "சேர்க்க",
    "சேர்க்கவும்",
    "சேர்த்து",
    "போடுங்க",
    "ஊற்றவும்",
    "கலக்கவும்",
    "serthu",
    "serunga",
    "podunga",
    "डालें",
    "डालो",
    "डाल",
    "dalo",
    "daalo",
    "मिलाएं",
    "मिलाएँ",
}
LINE_END = re.compile(r"[.!।]\s*$")
DIVIDER = re.compile(
    r"[.!।;](?=\s|$)|,?\s+(?:and then|and|then)\s+(?=(?:add|put|take|use|mix|measure|combine|pour)\s)",
    re.I,
)
DIGITS = str.maketrans("०१२३४५६७८९௦௧௨௩௪௫௬௭௮௯", "01234567890123456789")


def normalize(text: str) -> str:
    return (
        unicodedata.normalize("NFC", text.replace("\u200c", "").replace("\u200d", ""))
        .translate(DIGITS)
        .casefold()
    )


GLYPHS = {"¼": "1/4", "½": "1/2", "¾": "3/4", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8"}


def decimal(words: list[str]) -> str | None:
    if words in (["three", "quarters"], ["three", "quarter"]):
        return "0.75"
    if words == ["half", "a"]:
        return "0.5"
    if len(words) == 1 and len(words[0]) > 1 and words[0][-1] in GLYPHS:
        whole = words[0][:-1]
        if not re.fullmatch(r"[1-9][0-9]{0,5}", whole):
            return None
        words = [whole, words[0][-1]]
    words = [GLYPHS.get(w, w) for w in words]
    if words == ["one", "quarter"]:
        return "0.25"
    if words == ["one", "half"]:
        return "0.5"
    if not words or len(words) > 4:
        return None
    head = NUMBERS.get(words[0], words[0])
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.[0-9]{1,6}|/[1-9][0-9]{0,5})?", head):
        return None
    value = Fraction(head)
    if not value:
        return None
    if len(words) > 1:
        if not head.isdecimal():
            return None
        if words[1:] == ["and", "a", "half"]:
            value += Fraction(1, 2)
        elif len(words) == 2 and re.fullmatch(r"[1-9][0-9]{0,5}/[1-9][0-9]{0,5}", words[1]):
            part = Fraction(words[1])
            if part >= 1:
                return None
            value += part
        else:
            return None
    # A rounded third would put an unsupported value in an exact decimal field.
    scaled = value * 1_000_000
    if scaled.denominator != 1 or value >= 1_000_000:
        return None
    whole, tail = divmod(scaled.numerator, 1_000_000)
    return f"{whole}.{tail:06d}".rstrip("0").rstrip(".")


def _clauses(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    for match in DIVIDER.finditer(text):
        yield start, match.start()
        start = match.end()
    if text[start:].strip():
        yield start, len(text)


def _parse(segment: Segment, left: int, right: int, require_action: bool) -> Amount | None:
    matches = list(re.finditer(r"\S+", segment.text[left:right]))
    words = [normalize(m[0]) for m in matches]
    if not 3 <= len(words) <= 12:
        return None
    lo, hi = 0, len(words)
    if words[lo] in {"first", "next", "now", "then", "first,", "next,", "now,", "then,"}:
        lo += 1
    if words[lo] in {"i", "you", "we"} and words[lo + 1] in LEADS:
        lo += 1
    if words[lo] in LEADS:
        lo += 1
    elif words[-1] in ENDS:
        hi -= 1
    elif require_action or lo:
        return None
    body = words[lo:hi]
    if len(body) < 3 or sum(t in INGREDIENTS for t in body) != 1:
        return None
    if body[-1] in INGREDIENTS:
        ingredient = body[-1]
        unit_pos = hi - (3 if body[-2] == "of" else 2)
        value = words[lo:unit_pos]
    elif body[0] in INGREDIENTS:
        ingredient = body[0]
        unit_pos = hi - 1
        value = words[lo + 1 : unit_pos]
    else:
        return None
    unit = words[unit_pos]
    if unit not in UNITS or (
        value == ["do"]
        and unit
        not in {
            "chamach",
            "chammach",
            "चम्मच",
            "कप",
            "कटोरी",
            "ग्राम",
            "किलो",
            "गिलास",
            "लीटर",
            "katori",
        }
    ):
        return None
    canonical = decimal(value)
    if canonical is None:
        return None
    a = left + matches[lo].start()
    b = left + matches[hi - 1].end()
    return Amount(
        ingredient=INGREDIENTS[ingredient],
        value=canonical,
        unit=UNITS[unit],
        unit_status="KNOWN",
        source_type="STATED",
        source_span_id=f"{segment.segment_id}:{a}-{b}",
        correction_id=None,
    )


def stated(segment: Segment) -> tuple[Amount, ...]:
    """Reject partial parses and alternative readings of the same ingredient."""
    parts = list(_clauses(segment.text))
    if not 1 <= len(parts) <= 16:
        return ()
    result: list[Amount] = []
    for start, stop in parts:
        amount = _parse(segment, start, stop, len(parts) > 1)
        if amount is None or any(a.ingredient == amount.ingredient for a in result):
            return ()
        result.append(amount)
    return tuple(result)

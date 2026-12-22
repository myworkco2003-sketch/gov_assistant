import re

_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_NON_WORD = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")
_LETTER_MAP = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}
)


def normalize_ar(text: str) -> str:
    """توحيد النص العربي للمقارنة: حذف التشكيل والتطويل وتوحيد الألف والياء والتاء المربوطة."""
    text = _DIACRITICS.sub("", text or "").translate(_LETTER_MAP)
    text = _NON_WORD.sub(" ", text)
    return _SPACES.sub(" ", text).strip().lower()


def _rx(words: list[str]) -> re.Pattern:
    # الكلمة كاملة، مع إمكانية سابقة (ال/و/ب/ل) ولاحقة بسيطة
    return re.compile(
        r"(?:^|\s)(?:وال|بال|لل|ال|و|ب|ل)?(?:"
        + "|".join(words)
        + r")(?:ه|ها|ات|ين)?(?=\s|$)"
    )


# ترتيب القائمة = أولوية العرض
_INTENTS = [
    ("fees", _rx(["رسوم", "رسم", "كلفه", "تكلفه", "تكاليف", "يكلف", "تكلف",
                  "سعر", "اسعار", "اجور", "اجره", "مصاريف", "مجاني", "مجانا",
                  "ادفع", "يدفع"])),
    ("papers", _rx(["اوراق", "ورق", "ورقه", "وثائق", "وثيقه", "مستندات",
                    "ثبوتيات", "مطلوب", "احتاج", "محتاج", "بدي جيب"])),
    ("link", _rx(["رابط", "روابط", "لينك"])),
    ("place", _rx(["وين", "اين", "مكان", "عنوان", "مديريه", "دائره", "موقع"])),
    ("stages", _rx(["خطوات", "خطوه", "مراحل", "اجراءات", "طريقه", "كيف",
                    "اقدم", "اتقدم", "تقديم", "اعمل"])),
    ("description", _rx(["شو هي", "ما هي", "ماهي", "ما هو", "شو هو", "نبذه",
                         "وصف", "تعريف", "شرح", "شو يعني"])),
]


def detect_intents(normalized: str) -> list[str]:
    """الأقسام التي يسأل عنها المستخدم (أوراق، رسوم، خطوات...) بالترتيب."""
    found = [key for key, rx in _INTENTS if rx.search(normalized)]

    # في تركيب «وين أقدم الطلب؟» المقصود مكان تقديمه، لا خطوات التقديم.
    # أما «كيف أقدم الطلب؟» فتبقى ضمن مراحل التنفيذ.
    tokens = set(normalized.split())
    if "place" in found and ({"وين", "اين"} & tokens) and "stages" in found:
        found.remove("stages")

    if len(found) > 1 and "description" in found:
        found.remove("description")
    return found


_STOP_RAW = """شو ماذا ما هي هو هم كم قديش قداش اديش كيف وين اين متى ليش لماذا هل
بدي بدنا اريد نريد ممكن لو سمحت يا انا لي لنا عن على في من الى مع او ثم اذا عند
لدي حدا بعد قبل بس كمان كذلك هاد هاي هذا هذه ذلك تلك الي اللي التي الذي
يعني شغله شي شيء لازم يجب بيتطلب يتطلب تتطلب احتاج احتاجه بدك"""
STOPWORDS = {normalize_ar(w) for w in _STOP_RAW.split()}


def content_words(normalized: str) -> list[str]:
    """الكلمات التي تحمل موضوع السؤال (بدون أدوات الاستفهام وكلمات الأقسام مثل رسوم وأوراق)."""
    words = []
    for token in normalized.split():
        if len(token) < 3 or token in STOPWORDS:
            continue
        if token[0] in "وف" and token[1:] in STOPWORDS:
            continue
        if any(rx.search(token) for _, rx in _INTENTS):
            continue
        words.append(token)
    return words

import pytest

from app.text.arabic import normalize_arabic, remove_diacritics, tokenize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("إلى", "الي"),
        ("أحمد", "احمد"),
        ("آمنة", "امنه"),
        ("مدرسة", "مدرسه"),
        ("مستشفى", "مستشفي"),
        ("مسؤول", "مسوول"),
        ("رئيس", "رييس"),
        ("مُحَمَّدٌ", "محمد"),
        ("جمـــيل", "جميل"),
        ("مرحباً، كيف الحال؟", "مرحبا كيف الحال"),
        ("عام ٢٠٢٦", "عام 2026"),
        ("  كلام   كثير  ", "كلام كثير"),
        ("Hello WORLD", "hello world"),
        ("", ""),
    ],
)
def test_normalize_arabic(raw, expected):
    assert normalize_arabic(raw) == expected


def test_normalization_makes_spelling_variants_equal():
    assert normalize_arabic("ذهبتُ إلى المدرسة") == normalize_arabic("ذهبت الى المدرسه")


def test_remove_diacritics_keeps_letters():
    assert remove_diacritics("كَتَبَ") == "كتب"


def test_tokenize_splits_normalized_words():
    assert tokenize("الجوُّ اليومَ حارٌّ!") == ["الجو", "اليوم", "حار"]


def test_detect_language():
    from app.text.language import detect_language, supported

    assert detect_language("متى موعد التسليم؟") == "ar"
    assert detect_language("When is the deadline?") == "en"
    assert detect_language("وش معنى API؟") == "ar"
    assert detect_language("123", default="en") == "en"
    assert supported("fr") == "ar" and supported("en") == "en"

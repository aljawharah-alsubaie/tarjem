import jiwer
import pytest

from app.text.metrics import cer, edit_counts, wer


def test_perfect_match_is_zero():
    assert wer("الجو اليوم حار", "الجو اليوم حار") == 0.0


def test_one_substitution_in_four_words():
    # The example from the lesson: 1 error / 4 words = 25%
    assert wer("الجو اليوم حار جدا", "الجو اليوم حر جدا") == pytest.approx(0.25)


def test_error_types_are_counted():
    counts = edit_counts(["a", "b", "c"], ["a", "x", "c", "d"])
    assert (counts.substitutions, counts.deletions, counts.insertions) == (1, 0, 1)
    counts = edit_counts(["a", "b", "c"], ["a", "c"])
    assert (counts.substitutions, counts.deletions, counts.insertions) == (0, 1, 0)


def test_wer_can_exceed_one():
    # Many inserted words: more errors than reference words.
    assert wer("كلمة", "كلمة اولي ثانية ثالثة") == pytest.approx(3.0)


def test_normalization_removes_spelling_only_errors():
    reference = "ذهبت إلى المدرسة"
    hypothesis = "ذهبت الى المدرسه"
    assert wer(reference, hypothesis, normalize=False) == pytest.approx(2 / 3)
    assert wer(reference, hypothesis, normalize=True) == 0.0


def test_matches_jiwer_without_normalization():
    reference = "اليوم قاعدة أسوي مشروع جديد مع الفريق"
    hypothesis = "اليوم قاعده اسوي مشروح جديد الفريق كله"
    assert wer(reference, hypothesis, normalize=False) == pytest.approx(
        jiwer.wer(reference, hypothesis)
    )


def test_cer_counts_characters():
    assert cer("حار", "حر") == pytest.approx(1 / 3)


def test_empty_reference():
    assert wer("", "") == 0.0
    assert wer("", "كلمة") == 1.0

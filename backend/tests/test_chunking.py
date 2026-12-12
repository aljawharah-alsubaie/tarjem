import pytest

from app.text.chunking import TimedText, build_chunks


def seg(start, end, words):
    return TimedText(start, end, " ".join(["كلمة"] * words))


def test_chunks_keep_time_ranges():
    segments = [seg(0, 5, 10), seg(5, 10, 10), seg(10, 15, 10)]
    chunks = build_chunks(segments, max_words=20, overlap_segments=0)
    assert [(c.start, c.end) for c in chunks] == [(0, 10), (10, 15)]


def test_overlap_repeats_last_segment():
    segments = [seg(0, 5, 10), seg(5, 10, 10), seg(10, 15, 10)]
    chunks = build_chunks(segments, max_words=20, overlap_segments=1)
    assert [(c.start, c.end) for c in chunks] == [(0, 10), (5, 15)]


def test_long_single_segment_becomes_its_own_chunk():
    chunks = build_chunks([seg(0, 30, 500)], max_words=100)
    assert len(chunks) == 1


def test_empty_segments_are_skipped():
    chunks = build_chunks([TimedText(0, 1, "  "), seg(1, 2, 3)], max_words=10)
    assert len(chunks) == 1 and chunks[0].start == 1


def test_invalid_arguments():
    with pytest.raises(ValueError):
        build_chunks([], max_words=0)
    with pytest.raises(ValueError):
        build_chunks([], overlap_segments=-1)

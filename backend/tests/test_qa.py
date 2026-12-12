from app.asr.fake_engine import DEFAULT_SEGMENTS, ENGLISH_SEGMENTS
from app.llm.client import LLMError
from app.qa.answer import NOT_FOUND_TOKEN, answer_question, build_prompt, format_time
from app.qa.retriever import BM25Index, search_terms
from app.summary.summarizer import extractive_summary, parse_reduce_output, summarize
from app.text.chunking import TimedText, build_chunks
from app.text.language import message


class StubModel:
    name = "stub-llm"

    def __init__(self, reply: str = "", fail: bool = False):
        self.reply = reply
        self.fail = fail
        self.prompts: list[str] = []

    def complete(self, system: str, user: str, max_tokens: int = 800) -> str:
        self.prompts.append(user)
        if self.fail:
            raise LLMError("down")
        return self.reply


def test_bm25_finds_relevant_chunk():
    index = BM25Index([s.text for s in DEFAULT_SEGMENTS])
    hits = index.search("متى موعد التسليم؟")
    assert hits and DEFAULT_SEGMENTS[hits[0].index].start == 9.5


def test_bm25_matches_spelling_variants():
    index = BM25Index(["الاجتماع في المدرسة", "شي ثاني تماما"])
    hits = index.search("المدرسه")
    assert hits[0].index == 0


def test_search_terms_drop_stopwords_and_prefixes():
    terms = search_terms("وش قالوا عن الموعد")
    assert "وش" not in terms and "الموعد" in terms and "موعد" in terms


def test_light_stem_removes_prefixes():
    from app.qa.retriever import light_stem

    assert light_stem("للاختبارات") == "اختبارات"
    assert light_stem("الاختبارات") == "اختبارات"
    assert light_stem("والمشروع") == "مشروع"
    assert light_stem("ولد") == "ولد"  # too short to strip


def test_extractive_answer_without_llm():
    result = answer_question("مين مسؤول عن قاعدة البيانات", DEFAULT_SEGMENTS, chat_model=None)
    assert result.answered_by == "extractive"
    assert result.sources[0].start == 15.0


def test_no_match_returns_not_found():
    result = answer_question("كرة القدم", DEFAULT_SEGMENTS, chat_model=None)
    assert result.answer == message("not_found", "ar") and not result.found


def test_llm_answer_reorders_cited_sources():
    model = StubModel(reply="الاجتماع الجاي يوم الأحد [2].")
    result = answer_question("متى الاجتماع الجاي", DEFAULT_SEGMENTS, chat_model=model)
    assert result.answered_by == "stub-llm"
    assert "[1]" in model.prompts[0]
    assert len(result.sources) >= 1


def test_llm_failure_falls_back():
    result = answer_question("موعد التسليم", DEFAULT_SEGMENTS, chat_model=StubModel(fail=True))
    assert result.answered_by == "extractive-fallback" and result.sources


def test_llm_not_found_token_becomes_localized_message():
    result = answer_question(
        "موعد التسليم", DEFAULT_SEGMENTS, chat_model=StubModel(reply=NOT_FOUND_TOKEN)
    )
    assert result.answer == message("not_found", "ar") and result.sources == []
    english = answer_question(
        "deadline", ENGLISH_SEGMENTS, chat_model=StubModel(reply=NOT_FOUND_TOKEN)
    )
    assert english.answer == message("not_found", "en")


def test_prompt_contains_timestamps():
    from app.qa.answer import Source

    prompt = build_prompt("سؤال", [Source(65, 70, "نص", 1.0)])
    assert "01:05" in prompt and "Question: سؤال" in prompt


def test_format_time():
    assert format_time(5) == "00:05"
    assert format_time(3725) == "1:02:05"


def test_extractive_summary_picks_sentences():
    text = " ".join(s.text for s in DEFAULT_SEGMENTS)
    result = extractive_summary(text, max_sentences=2)
    assert result.produced_by == "extractive" and len(result.points) == 2


def test_summarize_with_llm_parses_json():
    reply = '```json\n{"summary": "ملخص الاجتماع", "points": ["التسليم نهاية الشهر"]}\n```'
    result = summarize(DEFAULT_SEGMENTS, StubModel(reply=reply))
    assert result.summary == "ملخص الاجتماع" and result.points == ["التسليم نهاية الشهر"]


def test_summarize_empty():
    assert summarize([TimedText(0, 1, " ")], None).produced_by == "empty"


def test_parse_reduce_output_handles_plain_text():
    assert parse_reduce_output("مجرد نص") == ("مجرد نص", [])


# ---------- English ----------
def test_english_question_on_english_recording():
    result = answer_question("What deadline was agreed?", ENGLISH_SEGMENTS, chat_model=None)
    assert result.language == "en"
    assert result.answer.startswith("Closest passage")
    assert result.sources[0].start == 9.5


def test_english_question_on_arabic_recording_gets_english_message():
    result = answer_question("football results", DEFAULT_SEGMENTS, chat_model=None)
    assert result.answer == message("not_found", "en")


def test_english_stopwords_and_plurals():
    terms = search_terms("What are the meetings about?")
    assert "what" not in terms and "the" not in terms
    assert "meetings" in terms and "meeting" in terms


def test_summary_prompt_uses_recording_language():
    model = StubModel(reply='{"summary": "ok", "points": []}')
    summarize(ENGLISH_SEGMENTS, model, language="en")
    assert len(model.prompts) == 2  # one part + the final combine step


def test_extractive_summary_uses_segments_when_text_has_no_punctuation():
    # What faster-whisper returned for a real 16-second Saudi recording.
    segments = [
        TimedText(0, 2, "اليوم قاعدة أسوي مشروع"),
        TimedText(2, 5, "اللي مع سدايا"),
        TimedText(5, 9, "فكرة المشروع هي أن أسجل الصوت"),
        TimedText(9, 11, "ويطلع لي ملخص"),
        TimedText(11, 13, "وممكن أسأل عن الأشياء"),
        TimedText(13, 15, "اللي في هذا التسجيل"),
    ]
    result = summarize(segments, None)
    assert len(result.points) > 1
    assert all(len(point.split()) < 8 for point in result.points)


def test_extractive_answer_narrows_to_one_sentence():
    # Jojo's real recording: 15 seconds, so the whole text is one chunk.
    segments = [
        TimedText(0, 2, "اليوم قاعدة أسوي مشروع"),
        TimedText(2, 5, "اللي أم عسكر صدايا"),
        TimedText(5, 9, "فكرة المشروح هي أن أثجر الصوتي"),
        TimedText(9, 11, "وضلالي ملخص"),
        TimedText(11, 13, "وممكن أسأل عن الأشياء"),
        TimedText(13, 15, "اللي في هذا التسجيل"),
    ]
    chunks = build_chunks(segments)
    assert len(chunks) == 1

    result = answer_question("وش قاعده اسوي ؟", chunks, None, segments=segments)
    assert result.sources[0].start == 0 and result.sources[0].end == 2
    assert "اليوم قاعدة أسوي مشروع" in result.answer
    assert result.sources[1].end == 15  # the whole passage is still offered

    short = answer_question("وش يطلع ملخص؟", chunks, None, segments=segments)
    assert "ملخص" in short.sources[0].text

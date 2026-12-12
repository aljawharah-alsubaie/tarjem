from app.asr.fake_engine import DEFAULT_SEGMENTS
from app.llm.client import LLMError
from app.qa.answer import NOT_FOUND, answer_question, build_prompt, format_time
from app.qa.retriever import BM25Index, search_terms
from app.summary.summarizer import extractive_summary, parse_reduce_output, summarize
from app.text.chunking import TimedText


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
    assert result.answer == NOT_FOUND and result.sources == []


def test_llm_answer_reorders_cited_sources():
    model = StubModel(reply="الاجتماع الجاي يوم الأحد [2].")
    result = answer_question("متى الاجتماع الجاي", DEFAULT_SEGMENTS, chat_model=model)
    assert result.answered_by == "stub-llm"
    assert "[1]" in model.prompts[0]
    assert len(result.sources) >= 1


def test_llm_failure_falls_back():
    result = answer_question("موعد التسليم", DEFAULT_SEGMENTS, chat_model=StubModel(fail=True))
    assert result.answered_by == "extractive-fallback" and result.sources


def test_llm_not_found_clears_sources():
    result = answer_question(
        "موعد التسليم", DEFAULT_SEGMENTS, chat_model=StubModel(reply=NOT_FOUND)
    )
    assert result.answer == NOT_FOUND and result.sources == []


def test_prompt_contains_timestamps():
    from app.qa.answer import Source

    prompt = build_prompt("سؤال", [Source(65, 70, "نص", 1.0)])
    assert "01:05" in prompt and "السؤال: سؤال" in prompt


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

from __future__ import annotations

import io
import wave
from types import SimpleNamespace

import pytest

from voice_agent import services
from voice_agent.config import ConfigError, load_config
from voice_agent.services import build_llm, build_stt, build_tts, build_vad
from voice_agent.stt_filter import clean_transcript, drop_phantom_sentences


@pytest.fixture
def groq_env(base_env):
    return {
        "KNOWLEDGE_PATH": base_env["KNOWLEDGE_PATH"],
        "GROQ_API_KEY": "groq-test-key",
        "LLM_PROVIDER": "groq",
        "STT_PROVIDER": "groq",
        "TTS_PROVIDER": "piper",
        "TTS_VOICE": "vi_VN-vais1000-medium",
    }


def test_only_groq_key_needed(groq_env):
    cfg = load_config(groq_env)
    cfg.validate()
    assert "groq-test-key" not in str(cfg.summary())
    with pytest.raises(ConfigError, match="GROQ_API_KEY"):
        load_config({**groq_env, "GROQ_API_KEY": ""}).validate()


def test_piper_rejects_openai_voice(groq_env):
    with pytest.raises(ConfigError, match="TTS_VOICE"):
        load_config({**groq_env, "TTS_VOICE": "marin"}).validate()


def test_groq_services(groq_env):
    cfg = load_config(groq_env)
    stt, llm = build_stt(cfg), build_llm(cfg, "x")
    assert stt._settings.language == "vi"
    assert build_vad(cfg).params.start_secs == 0.2
    assert llm._settings.reasoning_effort == "low"
    assert "api.groq.com" in str(llm._client.base_url)


def test_reasoning_effort_only_for_gpt_oss(groq_env):
    llm = build_llm(load_config({**groq_env, "LLM_MODEL": "qwen/qwen3.8-27b"}), "x")
    assert llm._settings.reasoning_effort is None


def test_piper_speed_is_inverted(groq_env, monkeypatch):
    pytest.importorskip("piper")
    from pipecat.services.piper import tts

    monkeypatch.setattr(services, "_tune_piper", lambda voice: None)
    monkeypatch.setattr(tts, "download_voice", lambda *a, **k: None)
    monkeypatch.setattr(tts.PiperVoice, "load", lambda *a, **k: SimpleNamespace())
    service = build_tts(load_config({**groq_env, "TTS_SPEED": "1.25"}))
    assert service._settings.length_scale == 0.8


@pytest.mark.parametrize(
    ("heard", "expected"),
    [
        (" Cảm ơn.", ""),
        ("Cảm ơn các bạn đã theo dõi và hẹn gặp lại. Cảm ơn. Bye bye", ""),
        ("Hãy subscribe cho kênh Ghiền Mì Gõ Để không bỏ lỡ những video hấp dẫn", ""),
        ("Mấy giờ hết hạn? Cảm ơn các bạn đã theo dõi.", "Mấy giờ hết hạn?"),
        ("Tạm biệt mọi người.", ""),
        ("Cảm ơn bạn, video demo dài mấy phút?", "Cảm ơn bạn, video demo dài mấy phút?"),
    ],
)
def test_drop_phantom_sentences(heard, expected):
    assert drop_phantom_sentences(heard) == expected


async def test_groq_stt_applies_filter(groq_env):
    seen = []
    stt = build_stt(load_config(groq_env), lambda *a: seen.append(a))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x40" * 8000)  # nửa biên độ, 0.5 giây

    async def create(**kwargs):
        return SimpleNamespace(text=" Cảm ơn.")

    stt._client = SimpleNamespace(
        audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create))
    )
    assert (await stt._transcribe(buffer.getvalue())).text == ""
    assert seen == [("Cảm ơn.", "", {"secs": 0.5, "dbfs": -6.0})]


def test_turn_detection(groq_env):
    assert services.build_turn_strategies(load_config(groq_env)) is None
    cfg = load_config({**groq_env, "TURN_DETECTION": "vad"})
    (stop,) = services.build_turn_strategies(cfg).stop
    assert type(stop).__name__ == "SpeechTimeoutUserTurnStopStrategy"
    with pytest.raises(ConfigError, match="TURN_DETECTION"):
        load_config({**groq_env, "TURN_DETECTION": "xyz"}).validate()


def test_fix_misheard_chatgpt():
    # Hai câu đầu là lỗi nghe thật trong phiên đo.
    assert "ChatGPT" in clean_transcript("Sài chất dbt viết code có bị khống không?")
    assert "ChatGPT" in clean_transcript("Sài chát GBT viết code có bê cấm không?")
    assert clean_transcript("Chất lượng repo mấy điểm?") == "Chất lượng repo mấy điểm?"


async def test_handler_reports_search(groq_env):
    from voice_agent.knowledge import KnowledgeBase
    from voice_agent.tools import make_knowledge_handler

    cfg = load_config(groq_env)
    seen = []

    async def done(result):
        pass

    handler = make_knowledge_handler(
        KnowledgeBase.from_file(cfg.knowledge_path), cfg, lambda *a: seen.append(a)
    )
    await handler(SimpleNamespace(arguments={"query": "câu hỏi"}, result_callback=done))
    assert seen == [("câu hỏi", True, "Câu hỏi?")]


@pytest.mark.parametrize(
    "heard",
    [
        "Một nhóm tối đa mấy người?",
        "Một nhóm tối tra mấy bạn",
        "Một nhóm túi ra mấy bạn",
        "quy định số người mỗi nhóm",
    ],
)
def test_group_size_question_is_found(heard):
    from voice_agent.knowledge import KnowledgeBase

    from .conftest import ROOT

    kb = KnowledgeBase.from_file(ROOT / "knowledge" / "faq.md")
    hits = kb.search(clean_transcript(heard), min_score=0.2)
    assert hits and hits[0].entry.question.startswith("Một nhóm tối đa")


def test_search_result_is_injected_before_answering(groq_env):
    asked = []

    def retrieve(query):
        asked.append(query)
        return {"found": False, "results": []}

    llm = build_llm(load_config(groq_env), "x", retrieve)

    def sent(*messages):
        return llm.build_chat_completion_params(
            {"messages": list(messages), "tools": [{"type": "function"}], "tool_choice": "auto"}
        )["messages"]

    question = {"role": "user", "content": "Lộ API key thì sao?"}
    messages = sent(question)
    assert asked == ["Lộ API key thì sao?"]
    assert [m["role"] for m in messages[-3:]] == ["user", "assistant", "tool"]
    assert '"found": false' in messages[-1]["content"]
    sent(question, {"role": "tool", "tool_call_id": "1", "content": "{}"})
    assert len(asked) == 1

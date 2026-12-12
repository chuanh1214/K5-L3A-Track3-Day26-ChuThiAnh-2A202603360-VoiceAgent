"""Factory tạo service STT / LLM / TTS / VAD từ AgentConfig.

Muốn thêm provider mới: thêm nhánh trong hàm tương ứng, thêm tên vào
``*_PROVIDERS`` trong config.py, thêm API key vào ``API_KEY_ENV`` và viết test.
Constructor của Pipecat không mở kết nối mạng, nên test được với key giả.
"""

from __future__ import annotations

import json
from typing import Any

from .config import AgentConfig
from .stt_filter import clean_transcript, describe_audio
from .tools import SEARCH_KNOWLEDGE

# CPU ít nhân: để Piper chiếm hết luồng thì âm thanh đang phát bị đứt đoạn.
PIPER_THREADS = 2
# TURN_DETECTION=vad: chờ thêm sau VAD_STOP_SECS, phòng khi người dùng nói tiếp.
VAD_TURN_GRACE_SECS = 0.4


def _language(code: str):
    from pipecat.transcriptions.language import Language

    return Language(code)


def _drop_empty(**kwargs: Any) -> dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v not in (None, "")}


def build_stt(cfg: AgentConfig, on_segment=None):
    """``on_segment(raw, kept, audio)`` nhận câu gốc và câu sau khi lọc (chỉ với groq)."""
    model = cfg.model_for("stt")
    if cfg.stt_provider == "openai":
        from pipecat.services.openai.stt import OpenAISTTService

        return OpenAISTTService(
            api_key=cfg.api_key("openai"),
            settings=OpenAISTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "deepgram":
        from pipecat.services.deepgram.stt import DeepgramSTTService

        return DeepgramSTTService(
            api_key=cfg.api_key("deepgram"),
            settings=DeepgramSTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "groq":
        from pipecat.services.groq.stt import GroqSTTService

        class FilteredGroqSTTService(GroqSTTService):
            async def _transcribe(self, audio: bytes):
                response = await super()._transcribe(audio)
                raw = response.text.strip()
                response.text = clean_transcript(raw)
                if on_segment:
                    on_segment(raw, response.text, describe_audio(audio))
                return response

        return FilteredGroqSTTService(
            api_key=cfg.api_key("groq"),
            settings=GroqSTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    raise ValueError(f"STT provider không hỗ trợ: {cfg.stt_provider}")


def build_llm(cfg: AgentConfig, system_instruction: str, retrieve=None):
    """``retrieve(query) -> dict``: tra tài liệu trước mỗi câu trả lời (chỉ với groq)."""
    common = _drop_empty(
        model=cfg.model_for("llm"),
        system_instruction=system_instruction,
        temperature=cfg.llm_temperature,
        max_tokens=cfg.llm_max_tokens,
    )
    if cfg.llm_provider == "openai":
        from pipecat.services.openai.llm import OpenAILLMService

        return OpenAILLMService(
            **_drop_empty(api_key=cfg.api_key("openai"), base_url=cfg.llm_base_url),
            settings=OpenAILLMService.Settings(**common),
        )
    if cfg.llm_provider == "anthropic":
        from pipecat.services.anthropic.llm import AnthropicLLMService

        return AnthropicLLMService(
            api_key=cfg.api_key("anthropic"),
            settings=AnthropicLLMService.Settings(**common),
        )
    if cfg.llm_provider == "groq":
        from pipecat.services.groq.llm import GroqLLMService

        # gpt-oss là model suy luận: giữ mức thấp để nhanh và không tốn hết LLM_MAX_TOKENS.
        effort = "low" if "gpt-oss" in common["model"] else None

        class GroundedGroqLLMService(GroqLLMService):
            def build_chat_completion_params(self, params_from_context) -> dict:
                params = super().build_chat_completion_params(params_from_context)
                if retrieve:
                    params["messages"] = with_search_result(params["messages"], retrieve)
                return params

        return GroundedGroqLLMService(
            api_key=cfg.api_key("groq"),
            settings=GroqLLMService.Settings(**common, **_drop_empty(reasoning_effort=effort)),
        )
    raise ValueError(f"LLM provider không hỗ trợ: {cfg.llm_provider}")


def with_search_result(messages: list[dict], retrieve) -> list[dict]:
    """Người dùng vừa nói: tra tài liệu sẵn và chèn kết quả như thể LLM đã gọi tool.

    Chỉ nhắc trong system prompt là chưa đủ: khi đo bằng giọng nói, cả gpt-oss-20b và 120b
    đều có lượt bỏ qua tool rồi tự bịa. Ép bằng ``tool_choice="required"`` thì Groq trả lỗi 400
    mỗi khi model không chịu gọi. LLM vẫn có thể tự gọi tool thêm nếu cần.
    """
    if not messages or messages[-1].get("role") != "user":
        return messages
    query = messages[-1].get("content")
    if not isinstance(query, str) or not query.strip():
        return messages
    call = {
        "id": "auto_search",
        "type": "function",
        "function": {
            "name": SEARCH_KNOWLEDGE,
            "arguments": json.dumps({"query": query}, ensure_ascii=False),
        },
    }
    result = json.dumps(retrieve(query), ensure_ascii=False)
    return [
        *messages,
        {"role": "assistant", "content": "", "tool_calls": [call]},
        {"role": "tool", "tool_call_id": call["id"], "content": result},
    ]


def build_tts(cfg: AgentConfig):
    model = cfg.model_for("tts")
    if cfg.tts_provider == "openai":
        from pipecat.services.openai.tts import OpenAIRealtimeTTSService

        return OpenAIRealtimeTTSService(
            api_key=cfg.api_key("openai"),
            settings=OpenAIRealtimeTTSService.Settings(
                **_drop_empty(
                    model=model,
                    voice=cfg.tts_voice,
                    language=_language(cfg.language),
                    speed=cfg.tts_speed,
                    instructions=cfg.tts_instructions,
                )
            ),
        )
    if cfg.tts_provider == "cartesia":
        from pipecat.services.cartesia.tts import CartesiaTTSService

        return CartesiaTTSService(
            api_key=cfg.api_key("cartesia"),
            settings=CartesiaTTSService.Settings(
                **_drop_empty(model=model, voice=cfg.tts_voice, language=_language(cfg.language))
            ),
        )
    if cfg.tts_provider == "piper":
        from pipecat.services.piper.tts import PiperTTSService

        # Piper chỉnh độ dài âm: số nhỏ là đọc nhanh, ngược với TTS_SPEED.
        service = PiperTTSService(
            settings=PiperTTSService.Settings(
                voice=cfg.tts_voice, length_scale=round(1 / cfg.tts_speed, 3)
            )
        )
        _tune_piper(service._voice)
        return service
    raise ValueError(f"TTS provider không hỗ trợ: {cfg.tts_provider}")


def _tune_piper(voice) -> None:
    """Giới hạn luồng CPU và đọc nháp một lần, vì lần tổng hợp đầu tiên rất chậm."""
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = PIPER_THREADS
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    voice.session = ort.InferenceSession(
        voice.session._model_path, options, providers=["CPUExecutionProvider"]
    )
    for _ in voice.synthesize("Xin chào."):
        pass


def build_turn_strategies(cfg: AgentConfig):
    """None = mặc định của Pipecat (mô hình smart-turn, tốn CPU). "vad" = chỉ chờ im lặng."""
    if cfg.turn_detection == "smart":
        return None
    from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
    from pipecat.turns.user_turn_strategies import UserTurnStrategies

    return UserTurnStrategies(
        stop=[SpeechTimeoutUserTurnStopStrategy(user_speech_timeout=VAD_TURN_GRACE_SECS)]
    )


def build_vad(cfg: AgentConfig):
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.audio.vad.vad_analyzer import VADParams

    return SileroVADAnalyzer(
        params=VADParams(
            confidence=cfg.vad_confidence,
            start_secs=cfg.vad_start_secs,
            stop_secs=cfg.vad_stop_secs,
        )
    )

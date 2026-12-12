"""Làm sạch kết quả Whisper: lọc câu tự bịa, sửa tên riêng hay nghe sai.

Whisper tự bịa khi đoạn âm thanh chỉ có tiếng ồn hoặc im lặng.

Whisper học từ phụ đề video nên hay sinh lời chào kết kênh ("Cảm ơn các bạn đã theo dõi").
Đo thử với nhiễu trắng: ``no_speech_prob`` gần 0 và ``avg_logprob`` ngang câu nói thật, nên
không lọc được bằng ngưỡng xác suất mà phải lọc theo câu.
Đánh đổi: người dùng chỉ nói đúng "Cảm ơn" hoặc "Bye bye" thì bot cũng bỏ qua.
"""

from __future__ import annotations

import io
import math
import re
import wave
from array import array

from .knowledge import normalize

# So khớp trên văn bản đã bỏ dấu, chữ thường.
_PHANTOM_ANYWHERE = re.compile(
    r"subscribe|ghien mi go|da theo doi|da xem video|hen gap lai|dang ky kenh"
)
# "ChatGPT" đọc kiểu Việt hay bị nghe thành "chát GBT", "chất dbt".
_MISHEARD_CHATGPT = re.compile(r"\bch[aáàâấầ]t\s*[gdj][bp]t\b", re.IGNORECASE)
# "tối đa" hay bị nghe thành "tối tra", "túi ra".
_MISHEARD_MAX = re.compile(r"\b(?:tối tra|túi ra|tối ra)\b", re.IGNORECASE)
_PHANTOM_WHOLE = re.compile(
    r"cam on( cac ban| moi nguoi)?|bye( bye)?|(xin )?(chao )?tam biet( cac ban| moi nguoi| quy vi)?"
)


def drop_phantom_sentences(text: str) -> str:
    """Bỏ các câu bịa, giữ nguyên phần còn lại. Trả về "" nếu không còn gì."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    kept = []
    for sentence in sentences:
        plain = normalize(sentence)
        if plain and not _PHANTOM_WHOLE.fullmatch(plain) and not _PHANTOM_ANYWHERE.search(plain):
            kept.append(sentence)
    return " ".join(kept)


def clean_transcript(text: str) -> str:
    text = _MISHEARD_CHATGPT.sub("ChatGPT", drop_phantom_sentences(text))
    return _MISHEARD_MAX.sub("tối đa", text)


def describe_audio(wav: bytes) -> dict[str, float]:
    """Độ dài (giây) và độ to (dBFS, 0 là to nhất) để biết micro có thu đủ rõ không."""
    with wave.open(io.BytesIO(wav)) as reader:
        samples = array("h", reader.readframes(reader.getnframes()))
        secs = len(samples) / reader.getframerate()
    rms = math.sqrt(sum(s * s for s in samples) / len(samples)) if samples else 0.0
    return {"secs": round(secs, 2), "dbfs": round(20 * math.log10(max(rms, 1) / 32768), 1)}

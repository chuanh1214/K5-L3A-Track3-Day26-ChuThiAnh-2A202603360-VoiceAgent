"""Đo latency mỗi lượt và thống kê từ transcript JSONL.

Latency = từ lúc người dùng thật sự im lặng (đã trừ VAD_STOP_SECS) đến lúc bot phát tiếng
đầu tiên phía server. Chưa gồm thời gian mạng và bộ đệm âm thanh của trình duyệt.
"""

from __future__ import annotations

import glob
import math
from pathlib import Path
from statistics import fmean

from .config import AgentConfig
from .transcript import TranscriptLogger, read_transcript


def config_record(cfg: AgentConfig) -> dict[str, object]:
    """Tham số cần để biết phiên này thuộc cấu hình tuning nào. Không chứa API key."""
    return {
        "stt": cfg.model_for("stt"),
        "llm": cfg.model_for("llm"),
        "tts": cfg.model_for("tts"),
        "voice": cfg.tts_voice,
        "max_tokens": cfg.llm_max_tokens,
        "vad_confidence": cfg.vad_confidence,
        "vad_start_secs": cfg.vad_start_secs,
        "vad_stop_secs": cfg.vad_stop_secs,
        "turn_detection": cfg.turn_detection,
        "interruptions": cfg.allow_interruptions,
    }


def build_latency_observer(transcript: TranscriptLogger):
    """Observer ghi một dòng ``role=latency`` cho mỗi lượt user → bot."""
    from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver

    observer = UserBotLatencyObserver()

    measured: list[float] = []

    @observer.event_handler("on_latency_measured")
    async def on_latency_measured(observer, latency: float):
        measured.append(latency)

    @observer.event_handler("on_latency_breakdown")
    async def on_latency_breakdown(observer, breakdown):
        # Sự kiện này cũng bắn cho câu chào đầu phiên; khi đó không có lượt nào được đo.
        if not measured:
            return
        parts = {c.label: round(c.duration_secs, 2) for c in breakdown.contributions}
        transcript.write_event("latency", secs=round(measured.pop(), 3), parts=parts)

    return observer


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile, p trong (0, 100]."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * p / 100) - 1)]


def summarize(records: list[dict]) -> dict[str, float | int] | None:
    """Thống kê latency; None nếu chưa có lượt nào được đo."""
    values = [r["secs"] for r in records if r.get("role") == "latency"]
    if not values:
        return None
    return {
        "turns": len(values),
        "mean": fmean(values),
        "p90": percentile(values, 90),
        "interrupted": sum(bool(r.get("interrupted")) for r in records),
    }


def expand_paths(patterns: list[str]) -> list[Path]:
    """Tự mở rộng ``*`` vì PowerShell không làm việc này cho chương trình ngoài."""
    return [Path(p) for pattern in patterns for p in sorted(glob.glob(pattern))]


def describe(path: Path) -> str:
    records = read_transcript(path)
    stats = summarize(records)
    config = next((r for r in records if r.get("role") == "config"), {})
    settings = " ".join(f"{k}={v}" for k, v in config.items() if k not in ("ts", "session", "role"))
    result = (
        f"{stats['turns']} lượt | TB {stats['mean']:.2f}s | p90 {stats['p90']:.2f}s | "
        f"bot bị ngắt {stats['interrupted']} lần"
        if stats
        else "chưa có lượt nào được đo"
    )
    return f"{path.name}\n  {settings or 'không có cấu hình'}\n  {result}"

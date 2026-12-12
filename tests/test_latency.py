from __future__ import annotations

import asyncio

import pytest

from voice_agent.cli import main
from voice_agent.config import load_config
from voice_agent.latency import (
    build_latency_observer,
    config_record,
    expand_paths,
    percentile,
    summarize,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def test_percentile_nearest_rank():
    assert percentile([3.0, 1.0, 2.0], 90) == 3.0
    assert percentile([float(i) for i in range(1, 11)], 90) == 9.0
    assert percentile([1.5], 90) == 1.5


def test_summarize_ignores_other_records():
    records = [
        {"role": "user", "text": "a"},
        {"role": "latency", "secs": 1.0},
        {"role": "assistant", "text": "b", "interrupted": True},
        {"role": "latency", "secs": 2.0},
    ]
    assert summarize(records) == {"turns": 2, "mean": 1.5, "p90": 2.0, "interrupted": 1}
    assert summarize([{"role": "user", "text": "a"}]) is None


def test_config_record_has_no_api_key(base_env):
    cfg = load_config(base_env)
    assert base_env["OPENAI_API_KEY"] not in str(config_record(cfg))


async def test_observer_measures_from_real_silence(tmp_path):
    """Bơm frame thật: người dùng im lặng 0.5s trước khi bot nói."""
    import time
    from types import SimpleNamespace

    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        VADUserStartedSpeakingFrame,
        VADUserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import FramePushed
    from pipecat.processors.frame_processor import FrameDirection

    log = TranscriptLogger("t", log_dir=tmp_path)
    observer = build_latency_observer(log)
    now = time.time()
    node = SimpleNamespace(name="test")
    for frame in (
        VADUserStartedSpeakingFrame(),
        VADUserStoppedSpeakingFrame(stop_secs=0.2, timestamp=now - 0.3),
        BotStartedSpeakingFrame(),
    ):
        await observer.on_push_frame(
            FramePushed(node, node, frame, FrameDirection.DOWNSTREAM, timestamp=0)
        )
    await asyncio.sleep(0.1)
    (record,) = read_transcript(log.path)
    assert record["role"] == "latency"
    assert record["secs"] == pytest.approx(0.5, abs=0.15)


def test_cli_latency_expands_glob(tmp_path, capsys):
    log = TranscriptLogger("abc", log_dir=tmp_path)
    log.write_event("config", vad_stop_secs=0.6)
    log.write_event("latency", secs=1.25)
    pattern = str(tmp_path / "transcript-*.jsonl")
    assert expand_paths([pattern]) == [log.path]
    assert main(["latency", pattern]) == 0
    out = capsys.readouterr().out
    assert "vad_stop_secs=0.6" in out
    assert "TB 1.25s" in out
    assert main(["latency", str(tmp_path / "none-*.jsonl")]) == 1

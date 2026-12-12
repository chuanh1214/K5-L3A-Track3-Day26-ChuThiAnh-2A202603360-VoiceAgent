from __future__ import annotations

from pathlib import Path

from voice_agent.client_ui import copy_without_bot_video


def test_installed_client_supports_hiding_bot_video(tmp_path):
    import pipecat_ai_prebuilt

    dist = Path(pipecat_ai_prebuilt.__file__).parent / "client" / "dist"
    assert copy_without_bot_video(dist, tmp_path)
    assert (tmp_path / "index.html").is_file()


def test_unknown_client_is_reported(tmp_path):
    (tmp_path / "src" / "assets").mkdir(parents=True)
    (tmp_path / "src" / "assets" / "a.js").write_text("x=1", encoding="utf-8")
    assert not copy_without_bot_video(tmp_path / "src", tmp_path / "out")

"""Ẩn khung "Bot video" trên trang client: agent chỉ có tiếng, khung này tốn chỗ và CPU.

Giao diện dựng sẵn của Pipecat có tuỳ chọn ``noBotVideo`` nhưng không mở ra ngoài, nên ta sửa
trên một bản sao tạm rồi phục vụ bản sao đó. Không đụng vào thư viện đã cài.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path

_BOT_VIDEO_DEFAULT = re.compile(r"(noBotVideo:[\w$]+=)!1")


def copy_without_bot_video(dist: Path, target: Path) -> bool:
    """Sao chép giao diện và bật ``noBotVideo``. False nếu bản Pipecat này không có tuỳ chọn."""
    shutil.copytree(dist, target, dirs_exist_ok=True)
    changed = 0
    for path in target.glob("assets/*.js"):
        text, count = _BOT_VIDEO_DEFAULT.subn(r"\1!0", path.read_text(encoding="utf-8"))
        if count:
            path.write_text(text, encoding="utf-8", newline="")
            changed += count
    return changed > 0


def hide_bot_video() -> None:
    from fastapi.staticfiles import StaticFiles
    from pipecat_ai_prebuilt import frontend

    dist = Path(frontend.__file__).parent / "client" / "dist"
    target = Path(tempfile.mkdtemp(prefix="voice-agent-ui-"))
    if copy_without_bot_video(dist, target):
        frontend.PipecatPrebuiltUI = StaticFiles(directory=target, html=True)

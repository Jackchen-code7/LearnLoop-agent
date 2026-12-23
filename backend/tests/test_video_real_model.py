"""W3 真实 faster-whisper 冒烟（默认 skip，手工验收用）。

运行示例（PowerShell）：
    $env:VIDEO_TEST_MODEL_DIR="D:\\Models\\faster-whisper-base"
    $env:VIDEO_TEST_MEDIA="D:\\path\\to\\sample.mp4"
    python -m pytest tests/test_video_real_model.py -q

可选：VIDEO_TEST_DEVICE（cpu/cuda，默认 cpu）、VIDEO_TEST_COMPUTE（默认 int8；
cuda 建议 float16）、VIDEO_TEST_LANGUAGE（默认 zh）、VIDEO_TEST_SECONDS（默认 30）。
"""

import importlib
import os
import sys
from pathlib import Path

import pytest

from core.registry import tools as tool_reg

_MODEL_DIR = os.environ.get("VIDEO_TEST_MODEL_DIR", "").strip()
_MEDIA = os.environ.get("VIDEO_TEST_MEDIA", "").strip()


def _transcribe_package() -> str:
    tool = tool_reg.resolve_tool("video_transcribe")
    assert tool is not None, "video_transcribe 未注册"
    return sys.modules[tool.__class__.__module__].__package__


@pytest.mark.skipif(
    not (_MODEL_DIR and _MEDIA),
    reason="未设置 VIDEO_TEST_MODEL_DIR / VIDEO_TEST_MEDIA，跳过真实模型冒烟",
)
def test_real_faster_whisper_transcribe_smoke(app, tmp_path):
    pkg = _transcribe_package()
    audio_mod = importlib.import_module(f"{pkg}.service.audio")
    whisper_mod = importlib.import_module(f"{pkg}.service.whisper")
    quality_mod = importlib.import_module(f"{pkg}.service.quality")

    assert Path(_MODEL_DIR).is_dir(), f"模型目录不存在：{_MODEL_DIR}"
    assert Path(_MEDIA).is_file(), f"测试媒体不存在：{_MEDIA}"

    seconds = float(os.environ.get("VIDEO_TEST_SECONDS", "30") or 30)
    device = os.environ.get("VIDEO_TEST_DEVICE", "cpu").strip().lower()
    compute = os.environ.get("VIDEO_TEST_COMPUTE", "int8").strip().lower()
    language = os.environ.get("VIDEO_TEST_LANGUAGE", "zh")

    wav = str(tmp_path / "window.wav")
    audio_mod.extract_window(_MEDIA, 0.0, seconds, wav)
    handle = whisper_mod.get_model(_MODEL_DIR, device, compute)
    raw, meta = whisper_mod.transcribe_audio(wav, handle, 0.0, language, soft_deadline_sec=600.0)
    assert raw, f"真实模型没有产出任何分段：{meta}"
    kept, stats, _ = quality_mod.process_batch(raw)
    report = quality_mod.finalize_report(stats)
    assert kept, report["warnings"]
    assert report["verdict"] in (quality_mod.VERDICT_OK, quality_mod.VERDICT_LOW)
    assert report["kept_chars"] > 0

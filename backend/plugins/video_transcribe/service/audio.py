"""音频处理：ffmpeg 切片与时长探测（转写按时间窗分批的底层支撑）。"""

import shutil
import subprocess
from pathlib import Path

from .errors import TranscribeError


def ffmpeg_available() -> bool:
    return bool(shutil.which("ffmpeg"))


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise TranscribeError(
            "VIDEO_TRANSCRIBE_DEPENDENCY_MISSING",
            "ffmpeg 未安装或不在 PATH 中（转写切片需要它）",
        )
    return exe


def probe_duration(path: str) -> float:
    """探测媒体总时长（秒）；失败返回 0.0。"""
    if not path or not Path(path).is_file():
        return 0.0
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe, "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=nw=1:nk=1", str(path),
                ],
                capture_output=True, text=True, timeout=30,
                encoding="utf-8", errors="ignore",
            )
            lines = (proc.stdout or "").strip().splitlines()
            if proc.returncode == 0 and lines:
                return max(0.0, float(lines[0]))
        except Exception:  # noqa: BLE001
            pass
    try:
        import av

        with av.open(str(path), mode="r", metadata_errors="ignore") as container:
            if container.duration:
                return max(0.0, float(container.duration) / float(av.time_base))
    except Exception:  # noqa: BLE001
        pass
    return 0.0


def extract_window(src_path: str, start_sec: float, duration_sec: float, out_path: str) -> str:
    """用 ffmpeg 把媒体指定时间窗切成 16kHz/单声道/16bit WAV。"""
    exe = _ffmpeg()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        exe, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", str(max(0.0, float(start_sec))),
        "-t", str(max(0.1, float(duration_sec))),
        "-i", str(src_path),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(out_path),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, timeout=300,
            encoding="utf-8", errors="ignore",
        )
    except subprocess.TimeoutExpired as exc:
        raise TranscribeError(
            "VIDEO_TRANSCRIBE_FAILED", "音频切片超时（ffmpeg >300s）"
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise TranscribeError(
            "VIDEO_TRANSCRIBE_FAILED", f"音频切片失败：{type(exc).__name__}: {exc}"
        ) from exc
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-3:]
        raise TranscribeError(
            "VIDEO_TRANSCRIBE_FAILED",
            "ffmpeg 音频切片失败：" + (" / ".join(tail)[:300] or f"exit={proc.returncode}"),
        )
    if not Path(out_path).is_file() or Path(out_path).stat().st_size <= 44:
        raise TranscribeError("VIDEO_TRANSCRIBE_FAILED", "音频切片产物为空（可能没有音轨）")
    return out_path

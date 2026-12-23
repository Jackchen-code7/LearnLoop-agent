"""E9 健康项：抓取依赖（yt-dlp / ffmpeg）是否可用。"""

from core.host import HealthItem

from .service import fetcher


def _check() -> tuple[bool, str]:
    missing: list[str] = []
    if not fetcher.ytdlp_available():
        missing.append("yt-dlp（pip install yt-dlp）")
    if not fetcher.ffmpeg_available():
        missing.append("ffmpeg（加入 PATH；用于媒体时长探测与音频切片）")
    if missing:
        return False, "视频抓取依赖缺失：" + "；".join(missing)
    return True, "视频抓取依赖就绪：yt-dlp 可导入，ffmpeg 在 PATH 中"


ITEMS = [HealthItem(name="video_fetch", check=_check, order=55)]

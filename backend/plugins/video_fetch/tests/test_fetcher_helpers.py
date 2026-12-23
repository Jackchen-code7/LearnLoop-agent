"""video.fetch 纯逻辑单测：yt-dlp 结构摊平与时长探测兜底。"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.video_fetch.service import fetcher  # noqa: E402


def test_pick_single_flattens_playlist():
    info = {"_type": "playlist", "entries": [{"id": "a", "title": "第一分P"}, {"id": "b"}]}
    picked = fetcher._pick_single(info)
    assert picked["id"] == "a"
    single = {"id": "c", "title": "单视频"}
    assert fetcher._pick_single(single) is single


def test_probe_duration_missing_file_is_zero():
    assert fetcher.probe_duration("") == 0.0
    assert fetcher.probe_duration(str(Path("__not_exists__") / "x.mp4")) == 0.0

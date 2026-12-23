"""E6 错误码：video.fetch（前缀 VIDEO_FETCH_）。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, CAT_INTERNAL, CAT_QUALITY, ErrorInfo

ERRORS = {
    "VIDEO_FETCH_BAD_INPUT": ErrorInfo(
        CAT_INPUT, "输入不合法：url 与 file_id 必须二选一，且取值有效"
    ),
    "VIDEO_FETCH_FAILED": ErrorInfo(
        CAT_CAPABILITY, "视频抓取失败：请检查链接、网络与抓取依赖"
    ),
    "VIDEO_FETCH_TOO_LONG": ErrorInfo(
        CAT_INPUT, "视频时长超过配置的 video.max_duration_minutes 上限"
    ),
    "VIDEO_FETCH_NOT_FOUND": ErrorInfo(CAT_INPUT, "来源记录不存在或已被删除"),
    "VIDEO_FETCH_DEPENDENCY_MISSING": ErrorInfo(
        CAT_CAPABILITY, "缺少抓取依赖：请安装 yt-dlp / ffmpeg 后重试"
    ),
    "VIDEO_FETCH_DB_FAILED": ErrorInfo(CAT_INTERNAL, "来源/段落的存储读写失败"),
    "VIDEO_FETCH_TOO_MANY": ErrorInfo(CAT_QUALITY, "一次提交的记录数量超出内部批处理上限"),
}

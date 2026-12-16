"""E6 错误码：video.transcribe（前缀 VIDEO_TRANSCRIBE_）。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, CAT_INTERNAL, CAT_QUALITY, ErrorInfo

ERRORS = {
    "VIDEO_TRANSCRIBE_BAD_INPUT": ErrorInfo(
        CAT_INPUT, "转写入参不合法：source_id 不得为空"
    ),
    "VIDEO_TRANSCRIBE_MODEL_MISSING": ErrorInfo(
        CAT_CAPABILITY,
        "本地转写模型不可用：请在设置页配置 video.whisper_dir / video.whisper_fallback_dir，"
        "并确认目录内是 faster-whisper（CTranslate2）模型",
    ),
    "VIDEO_TRANSCRIBE_DEPENDENCY_MISSING": ErrorInfo(
        CAT_CAPABILITY, "缺少转写运行依赖：请安装 faster-whisper / ffmpeg"
    ),
    "VIDEO_TRANSCRIBE_FAILED": ErrorInfo(
        CAT_INTERNAL, "语音转写失败：请检查音频文件、模型与运行环境"
    ),
    "VIDEO_TRANSCRIBE_LOW_QUALITY": ErrorInfo(
        CAT_QUALITY, "转写质量偏低：已显式标记并停止写入知识库，请更换模型或检查音源"
    ),
    "VIDEO_TRANSCRIBE_DB_FAILED": ErrorInfo(
        CAT_INTERNAL, "转写进度或段落写入失败"
    ),
}

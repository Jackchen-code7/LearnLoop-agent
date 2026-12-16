"""E6 错误码：video.entry（前缀 VIDEO_ENTRY_）。"""

from core.host import CAT_INPUT, CAT_INTERNAL, ErrorInfo

ERRORS = {
    "VIDEO_ENTRY_BAD_PARAMS": ErrorInfo(
        CAT_INPUT, "接口参数不合法：请检查 url/file_id、limit/offset 等取值"
    ),
    "VIDEO_ENTRY_NOT_FOUND": ErrorInfo(CAT_INPUT, "视频来源不存在或已被删除"),
    "VIDEO_ENTRY_STATE_CONFLICT": ErrorInfo(
        CAT_INPUT, "当前状态不允许该操作（任务执行中，请等待结束或先中止任务）"
    ),
    "VIDEO_ENTRY_DB_FAILED": ErrorInfo(CAT_INTERNAL, "视频来源数据读写失败"),
}

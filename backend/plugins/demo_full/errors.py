"""E6 错误码：前缀 DEMO_FULL_。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, ErrorInfo

ERRORS = {
    "DEMO_FULL_EMPTY_BODY": ErrorInfo(CAT_INPUT, "记录内容不能为空"),
    "DEMO_FULL_DB_FAILED": ErrorInfo(CAT_CAPABILITY, "本插件的数据表不可用，请检查数据库文件"),
}

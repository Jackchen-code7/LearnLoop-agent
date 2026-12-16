"""E6 错误码：前缀 KB_STORE_。"""

from core.host import CAT_INPUT, CAT_INTERNAL, ErrorInfo

ERRORS = {
    "KB_STORE_NOT_FOUND": ErrorInfo(CAT_INPUT, "知识条目不存在或已被删除"),
    "KB_STORE_DB_FAILED": ErrorInfo(CAT_INTERNAL, "知识库存储读写失败，请检查数据库文件是否可写"),
}

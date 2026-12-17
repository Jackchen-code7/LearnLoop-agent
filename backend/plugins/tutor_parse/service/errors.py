"""tutor.parse 领域错误：带错误码与可读说明，由工具层转成 ToolResult。"""


class TutorParseError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = str(code or "TUTOR_PARSE_FAILED")
        self.detail = str(detail or self.code)
        super().__init__(self.detail)

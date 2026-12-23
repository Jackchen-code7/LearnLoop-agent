"""转写服务内部错误（携带已登记错误码与可读细节）。"""


class TranscribeError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(detail or code)

"""tutor.guide 领域错误。"""


class TutorGuideError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = str(code or "TUTOR_GUIDE_DB_FAILED")
        self.detail = str(detail or self.code)
        super().__init__(self.detail)

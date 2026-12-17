"""tutor.draft 领域错误。"""


class TutorDraftError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = str(code or "TUTOR_DRAFT_DB_FAILED")
        self.detail = str(detail or self.code)
        super().__init__(self.detail)

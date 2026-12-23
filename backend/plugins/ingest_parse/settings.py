from core.host import SettingsContribution, SettingsGroup, get_setting

FORMS = ("docx", "pptx", "pdf", "md", "txt")
DEFAULT_FORMS = ",".join(FORMS)


def parse_forms(value: str) -> set[str]:
    return {part.strip().lower().lstrip(".") for part in value.split(",") if part.strip()}


def allowed_forms() -> set[str]:
    return parse_forms(get_setting("ingest.allowed_forms", DEFAULT_FORMS)).intersection(FORMS)


def _validate(patch, merged):
    problems = []
    forms = parse_forms(merged["ingest.allowed_forms"])
    if not forms or forms.difference(FORMS):
        problems.append({
            "key": "ingest.allowed_forms",
            "message": f"用英文逗号分隔，从 {DEFAULT_FORMS} 中至少选择一种格式",
        })
    if merged["ingest.chunk_target_chars"] > merged["ingest.chunk_max_chars"]:
        problems.append({
            "key": "ingest.chunk_target_chars",
            "message": "分块目标长度不能超过硬上限",
        })
    return problems


SETTINGS = SettingsContribution(
    group=SettingsGroup(key="ingest", label="资料摄入", order=810),
    fields={
        "ingest.allowed_forms": {"type": str, "label": "允许格式（英文逗号分隔）"},
        "ingest.chunk_target_chars": {"type": int, "min": 1, "label": "目标块长（字符）"},
        "ingest.chunk_max_chars": {"type": int, "min": 1, "label": "单块硬上限（字符）"},
    },
    defaults={
        "ingest.allowed_forms": DEFAULT_FORMS,
        "ingest.chunk_target_chars": 800,
        "ingest.chunk_max_chars": 1500,
    },
    validate=_validate,
)

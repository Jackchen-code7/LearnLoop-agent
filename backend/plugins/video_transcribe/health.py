"""E9 健康项：转写模型目录与运行依赖是否可用。"""

from core.host import HealthItem

from .service import whisper


def _check_model() -> tuple[bool, str]:
    return whisper.check_models()


def _check_deps() -> tuple[bool, str]:
    return whisper.check_dependencies()


ITEMS = [
    HealthItem(name="video_transcribe_model", check=_check_model, order=56),
    HealthItem(name="video_transcribe_deps", check=_check_deps, order=57),
]

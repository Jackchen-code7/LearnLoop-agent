"""E9 健康项：向量模型是否已配置且文件就绪。"""

from core.host import HealthItem

from .service import encoder as enc_service


def _check() -> tuple[bool, str]:
    ok, detail = enc_service.check_model_ready()
    if ok:
        return True, detail
    return False, f"{detail}（知识库可浏览，但写入向量与语义检索不可用）"


ITEMS = [HealthItem(name="kb_embed_model", check=_check, order=51)]

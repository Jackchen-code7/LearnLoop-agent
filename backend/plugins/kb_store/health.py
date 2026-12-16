"""E9 健康项：知识库存储表可读、条目/向量计数可见。"""

from core.host import HealthItem

from .service import repo


def _check() -> tuple[bool, str]:
    try:
        data = repo.stats()
        return True, (
            f"知识库存储可用：{data['items']} 条条目，{data['embeddings']} 条向量"
            f"（维度 {data['dim']}）"
        )
    except Exception as exc:  # noqa: BLE001
        return False, f"知识库存储不可用：{type(exc).__name__}: {exc}"


ITEMS = [HealthItem(name="kb_store", check=_check, order=50)]

"""E9 健康项：表格能查、记录条数可见。"""

from core.host import HealthItem, db


def _check_notes_table() -> tuple[bool, str]:
    from .models import DemoNote

    try:
        total = db.session.query(DemoNote).count()
        return True, f"plg_demo_full_note 可读，当前 {total} 条记录"
    except Exception as exc:  # noqa: BLE001
        return False, f"数据表不可用：{type(exc).__name__}: {exc}"


ITEMS = [HealthItem(name="demo_full", check=_check_notes_table, order=12)]

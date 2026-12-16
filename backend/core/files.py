"""平台文件存储：上传落盘、按标识读取、删除（W0 平台能力）。

调用方：
  - HTTP 接口 `api/files.py`（前端与其他客户端）
  - Host API `core.host.save_upload / file_path / delete_upload`（插件）

两者共用本模块实现，避免"接口一套、插件一套"的行为差异。

存储布局：`<uploads_dir>/<file_id>/<清洗后的原文件名>`。
file_id 为平台稳定标识（26 位），不可由调用方指定；目录内只放一个文件，
因此按 id 即可定位，原文件名只用于展示与下载头。
"""

import re
import shutil
from pathlib import Path

from config.settings import load_settings, uploads_dir
from core.errors import DomainError
from utils.ids import is_valid_id, new_id

_CHUNK = 1024 * 1024
_NAME_MAX = 120


def _safe_name(original: str) -> str:
    """清洗文件名：去掉路径与控制字符，保留中文与扩展名。"""
    raw = str(original or "upload.bin").replace("\\", "/").split("/")[-1].strip()
    cleaned = re.sub(r'[\x00-\x1f<>:"|?*]', "_", raw).strip(" .")
    if not cleaned:
        raise DomainError("BAD_FILENAME", "文件名清洗后为空")
    return cleaned[:_NAME_MAX]


def _max_bytes() -> int:
    mb = int((load_settings().get("storage") or {}).get("max_upload_mb") or 50)
    return max(1, mb) * 1024 * 1024


def save_upload(file_obj, *, max_mb: int | None = None) -> dict:
    """流式保存一个上传对象（werkzeug FileStorage 或任何带 filename/read 的对象）。

    返回 {"id", "name", "size", "path"}。
    异常：DomainError（BAD_FILENAME / EMPTY_FILE / FILE_TOO_LARGE / UPLOAD_FAILED）。
    """
    name = _safe_name(getattr(file_obj, "filename", "upload.bin"))
    if max_mb is None:
        limit = _max_bytes()
    else:
        limit = max(1, int(max_mb)) * 1024 * 1024

    fid = new_id()
    target_dir = uploads_dir() / fid
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / name

    size = 0
    try:
        with open(target, "wb") as out:
            while True:
                chunk = file_obj.read(_CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > limit:
                    raise DomainError(
                        "FILE_TOO_LARGE",
                        f"文件超过上限 {limit // (1024 * 1024)} MB",
                    )
                out.write(chunk)
    except DomainError:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001
        shutil.rmtree(target_dir, ignore_errors=True)
        raise DomainError("UPLOAD_FAILED", f"{type(exc).__name__}: {exc}") from exc

    if size == 0:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise DomainError("EMPTY_FILE", f"文件 {name} 为 0 字节")

    return {"id": fid, "name": name, "size": size, "path": str(target)}


def file_path(file_id: str) -> Path | None:
    """按文件 id 取落盘路径；id 非法或文件不存在返回 None。"""
    if not is_valid_id(file_id):
        return None
    folder = uploads_dir() / file_id
    if not folder.is_dir():
        return None
    files = [p for p in folder.iterdir() if p.is_file()]
    return files[0] if len(files) == 1 else None


def delete_upload(file_id: str) -> bool:
    """删除一个上传文件（整个目录）。不存在返回 False。"""
    if not is_valid_id(file_id):
        return False
    folder = uploads_dir() / file_id
    if not folder.is_dir():
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return True

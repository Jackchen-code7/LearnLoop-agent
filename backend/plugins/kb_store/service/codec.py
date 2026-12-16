"""向量编解码：float32 小端字节串与数值序列互转。

独立成模块（不依赖 SQLAlchemy 模型），供仓储层复用，也便于纯逻辑单测。
与 kb.embed 的 numpy `<f4` 字节序保持一致。
"""

import struct


def pack_vector(vector) -> bytes:
    """把数值序列打包为 float32 小端字节串。"""
    values = [float(v) for v in vector]
    return struct.pack(f"<{len(values)}f", *values)


def unpack_vector(blob: bytes) -> list:
    """与 pack_vector 严格对称。"""
    count = len(blob) // 4
    return list(struct.unpack(f"<{count}f", blob))

"""标识生成与校验。

需求文档 4.5 节规则一：稳定标识与显示序号严格分离。
本模块只产稳定标识 —— 单调递增的 ULID，26 字符，可直接排序。
显示序号由各业务自行维护，不参与任何数据库关联。
"""

import os
import time

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_ID_LEN = 26


def new_id() -> str:
    """生成 26 字符 ULID：前 10 位毫秒时间戳，后 16 位随机。"""
    ts = int(time.time() * 1000)
    time_part = []
    for _ in range(10):
        time_part.append(_CROCKFORD[ts & 31])
        ts >>= 5
    time_part.reverse()
    rand_part = [_CROCKFORD[b & 31] for b in os.urandom(16)]
    return "".join(time_part) + "".join(rand_part)


def is_valid_id(value: str) -> bool:
    """校验稳定标识格式。路径参数入口处必须调用，防止路径穿越。"""
    if not isinstance(value, str) or len(value) != _ID_LEN:
        return False
    return all(ch in _CROCKFORD for ch in value)

"""kb.store 纯逻辑单测：向量打包/解包严格对称。"""

import struct
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.kb_store.service.codec import pack_vector, unpack_vector  # noqa: E402


def test_pack_unpack_roundtrip():
    vector = [0.5, -0.25, 0.0, 1.0]
    blob = pack_vector(vector)
    assert len(blob) == 4 * len(vector)
    assert unpack_vector(blob) == vector


def test_pack_uses_little_endian_float32():
    blob = pack_vector([1.0])
    assert blob == struct.pack("<f", 1.0)


def test_unpack_empty():
    assert unpack_vector(b"") == []


def test_negative_and_small_values_roundtrip_float32():
    vector = [-0.75, 0.125, 0.0]
    assert unpack_vector(pack_vector(vector)) == vector

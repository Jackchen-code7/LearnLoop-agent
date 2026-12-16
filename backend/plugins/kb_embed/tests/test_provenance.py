"""kb.embed 纯逻辑单测：provenance 格式校验。"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.kb_embed.service.ingest import validate_provenance  # noqa: E402


def test_document_provenance():
    assert validate_provenance("mat-1", "document", "mat-1#page=12")
    assert validate_provenance("mat-1", "document", "mat-1#para=3")
    assert not validate_provenance("mat-1", "document", "mat-1#page=")
    assert not validate_provenance("mat-1", "document", "mat-1#page=abc")
    assert not validate_provenance("mat-1", "document", "mat-1#t=1-2")
    assert not validate_provenance("mat-1", "document", "mat-1#")
    assert not validate_provenance("mat-1", "document", "other#page=1")
    assert not validate_provenance("", "document", "mat-1#page=1")


def test_video_provenance():
    assert validate_provenance("v-1", "video", "v-1#t=183-215")
    assert validate_provenance("v-1", "video", "v-1#t=1.5-2.5")
    assert not validate_provenance("v-1", "video", "v-1#t=183")
    assert not validate_provenance("v-1", "video", "v-1#page=1")
    assert not validate_provenance("v-1", "video", "v-1#t=a-b")


def test_other_provenance():
    assert validate_provenance("o-1", "other", "o-1#chunk=3")
    assert validate_provenance("o-1", "other", "o-1#任意定位")
    assert not validate_provenance("o-1", "other", "o-1#")
    assert not validate_provenance("o-1", "other", "o-1")

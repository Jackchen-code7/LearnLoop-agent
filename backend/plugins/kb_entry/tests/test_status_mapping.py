"""kb.entry 纯逻辑单测：错误码 → HTTP 状态映射。"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.kb_entry.api import _status_for  # noqa: E402


def test_input_errors_map_to_400_or_404():
    assert _status_for("KB_STORE_NOT_FOUND") == 404
    assert _status_for("KB_SEARCH_EMPTY_QUERY") == 400
    assert _status_for("KB_QA_EMPTY_QUESTION") == 400
    assert _status_for("KB_ENTRY_BAD_PARAMS") == 400
    assert _status_for("BAD_PARAMS") == 400


def test_capability_and_quality_map_to_503():
    assert _status_for("KB_SEARCH_INDEX_EMPTY") == 503
    assert _status_for("KB_SEARCH_EMBED_FAILED") == 503
    assert _status_for("KB_EMBED_FAILED") == 503
    assert _status_for("KB_QA_LLM_FAILED") == 503
    assert _status_for("KB_QA_COVERAGE_NONE") == 503


def test_internal_errors_map_to_500():
    assert _status_for("KB_STORE_DB_FAILED") == 500
    assert _status_for("INTERNAL") == 500
    assert _status_for("NO_SUCH_TOOL") == 500

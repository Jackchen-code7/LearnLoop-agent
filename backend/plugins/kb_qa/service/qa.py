"""检索增强问答（RAG）：带引用、无覆盖不调用模型、引用必须可验证。

三条硬规则：
1. 检索无命中（或索引为空）→ 直接返回 covered=false、answer 说明
   "知识库暂无覆盖"，**不调用模型**；
2. citations 的 item_id 必须来自本次检索命中；模型给出的越界编号、
   不存在的 item_id 一律丢弃；
3. 模型没有给出任何可验证引用时不得编造出处，按无覆盖处理。
"""

import json
import re

from core.host import llm_available, llm_chat, resolve_tool

NO_COVERAGE_ANSWER = "知识库暂无覆盖：当前知识库中没有与问题相关的内容。"
_MAX_CONTEXT_CHARS = 6000
_CITATION_MARK = re.compile(r"\[(\d{1,2})\]")

SYSTEM_PROMPT = """你是学习资料知识库的问答助手。

规则：
1. 只能依据给定的资料回答，不得使用资料之外的知识；
2. 回答中的每个关键结论后用 [编号] 标注来源，编号取给定资料前的方括号数字；
3. 如果给定资料不足以回答这个问题，把 sufficient 设为 false，并在 answer 里说明"知识库暂无覆盖"以及缺什么，不要猜测；
4. 回答简洁，用中文，不要复述规则本身。

只输出一个 JSON 对象，不要任何额外文字：
{"answer": "带 [1] 这种标注的回答正文", "citations": [1], "sufficient": true}"""


class QaError(Exception):
    """问答层错误：携带错误码与可读细节。"""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(detail or code)


def _no_coverage(reason: str) -> dict:
    return {
        "answer": NO_COVERAGE_ANSWER,
        "citations": [],
        "covered": False,
        "reason": reason,
    }


def build_context(hits: list, max_chars: int = _MAX_CONTEXT_CHARS) -> tuple[str, list]:
    """按相关度顺序编号化命中结果；超长时在条目边界截断。"""
    used: list = []
    blocks: list = []
    total = 0
    for hit in hits:
        block = (
            f"[{len(used) + 1}] 出处：{hit.get('provenance', '')}"
            f"（来源类型：{hit.get('source_type', '')}）\n{hit.get('text', '')}"
        )
        if used and total + len(block) > max_chars:
            break
        used.append(hit)
        blocks.append(block)
        total += len(block) + 2
    return "\n\n".join(blocks), used


def extract_content(response) -> str:
    """从 llm_chat 的返回值中取出 assistant 文本。"""
    if response is None:
        return ""
    if isinstance(response, str):
        return response.strip()
    message = None
    if isinstance(response, dict):
        message = response.get("message")
    else:
        message = getattr(response, "message", None)
    content = None
    if message is not None:
        content = getattr(message, "content", None)
        if content is None and isinstance(message, dict):
            content = message.get("content")
    if content is None and isinstance(response, dict):
        content = response.get("content") or response.get("text")
    if content is None and isinstance(response, str):
        content = response
    return str(content or "").strip()


def parse_json_block(text: str):
    """从模型输出中提取 JSON 对象；容忍 ```json 围栏与前后说明文字。"""
    if not text:
        return None
    stripped = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", stripped, flags=re.S)
    candidate = fence.group(1).strip() if fence else stripped
    try:
        obj = json.loads(candidate)
    except (TypeError, ValueError):
        start, end = candidate.find("{"), candidate.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            obj = json.loads(candidate[start:end + 1])
        except (TypeError, ValueError):
            return None
    return obj if isinstance(obj, dict) else None


def resolve_citations(raw_citations, hits: list) -> list:
    """把模型给出的引用（编号或 item_id）映射到本次检索命中。

    无效引用（越界编号、不存在的 item_id、布尔值等）一律丢弃；
    返回去重后的 [{item_id, provenance}]，保持首次出现顺序。
    """
    by_id = {str(h.get("item_id")): h for h in hits}
    resolved: list = []
    seen: set = set()
    for ref in raw_citations or []:
        hit = None
        if isinstance(ref, bool):
            continue
        if isinstance(ref, int):
            idx = ref - 1
            if 0 <= idx < len(hits):
                hit = hits[idx]
        elif isinstance(ref, str):
            value = ref.strip()
            if value.isdigit():
                idx = int(value) - 1
                if 0 <= idx < len(hits):
                    hit = hits[idx]
            elif value in by_id:
                hit = by_id[value]
        if hit is None:
            continue
        item_id = str(hit.get("item_id") or "")
        if not item_id or item_id in seen:
            continue
        seen.add(item_id)
        resolved.append({
            "item_id": item_id,
            "provenance": str(hit.get("provenance") or ""),
        })
    return resolved


def citations_from_marks(answer_text: str, hits: list) -> list:
    """模型没给 citations 字段时，从正文的 [n] 标记提取（越界编号丢弃）。"""
    numbers: list = []
    for match in _CITATION_MARK.finditer(answer_text or ""):
        try:
            numbers.append(int(match.group(1)))
        except (TypeError, ValueError):
            continue
    return resolve_citations(numbers, hits)


def _search(question: str) -> list:
    search_tool = resolve_tool("kb_search")
    if search_tool is None:
        raise QaError("KB_QA_COVERAGE_NONE", "kb_search 工具未注册（依赖插件 kb.search 未启用）")
    searched = search_tool.run(ctx=None, query=question)
    if not searched.ok:
        if searched.error_code == "KB_SEARCH_INDEX_EMPTY":
            raise _IndexEmpty(searched.error or "索引为空")
        raise QaError(
            searched.error_code or "KB_QA_COVERAGE_NONE",
            f"检索失败：{searched.error}",
        )
    return list((searched.data or {}).get("hits") or [])


class _IndexEmpty(Exception):
    """内部信号：检索索引为空，按无覆盖处理。"""


def answer(question) -> dict:
    """kb_ask 的业务实现。返回 {answer, citations, covered, reason}。"""
    question = str(question or "").strip()
    if not question:
        raise QaError("KB_QA_EMPTY_QUESTION", "问题不能为空")

    try:
        hits = _search(question)
    except _IndexEmpty as exc:
        return _no_coverage(f"知识库索引为空或不可用：{exc}")

    if not hits:
        return _no_coverage("检索未命中任何条目，或相关度均低于阈值")

    if not llm_available():
        raise QaError(
            "KB_QA_LLM_FAILED",
            "未配置模型密钥（MKAP_LLM_API_KEY），无法进行检索增强问答",
        )

    context, used_hits = build_context(hits)
    if not used_hits:
        return _no_coverage("没有可放入上下文的知识条目")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"资料：\n{context}\n\n问题：{question}"},
    ]
    try:
        response = llm_chat(messages)
    except Exception as exc:  # noqa: BLE001
        raise QaError("KB_QA_LLM_FAILED", f"模型调用失败：{type(exc).__name__}: {exc}") from exc

    content = extract_content(response)
    if not content:
        raise QaError("KB_QA_LLM_FAILED", "模型返回内容为空")

    payload = parse_json_block(content)
    if payload is not None:
        model_answer = str(payload.get("answer") or "").strip()
        raw_citations = payload.get("citations") or []
        if payload.get("sufficient") is False:
            return {
                "answer": model_answer or "知识库暂无覆盖：给定资料不足以回答该问题。",
                "citations": [],
                "covered": False,
                "reason": "模型判断给定资料不足以回答该问题",
            }
    else:
        model_answer = content.strip()
        raw_citations = []

    citations = resolve_citations(raw_citations, used_hits)
    if not citations:
        citations = citations_from_marks(model_answer, used_hits)
    if not citations:
        return {
            "answer": "知识库暂无覆盖：给定资料不足以给出可验证出处的回答。",
            "citations": [],
            "covered": False,
            "reason": "模型回答未给出可验证的引用",
        }

    return {
        "answer": model_answer or "（模型未返回回答正文）",
        "citations": citations,
        "covered": True,
        "reason": "",
    }

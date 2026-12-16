"""本地向量化：ONNX 版 BGE 中文模型。

沿用既有实现的语义：
1. CLS pooling（取 last_hidden_state[:, 0]），不是均值池化；
2. L2 归一化后余弦相似度 = 点积；
3. 查询侧可按设置加 BGE v1.5 指令前缀，文档侧不加。

依赖（numpy / onnxruntime / tokenizers）延迟导入，并写在本插件 README
的「依赖」一节；不加入平台 requirements.txt，未安装/未配置时返回可读错误。
"""

import threading
from pathlib import Path

from core.host import get_setting

DEFAULT_MAX_LENGTH = 512
# BGE v1.5 官方推荐的中文检索指令
QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："

_ENCODERS: dict = {}
_LOCK = threading.Lock()


class EmbedError(Exception):
    """向量化层错误：携带错误码与可读细节，由 tools 层包装。"""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(detail or code)


def current_config() -> dict:
    """读取当前设置（设置组 kb 由本插件声明）。"""
    max_length = get_setting("kb.embedding_max_length", DEFAULT_MAX_LENGTH)
    try:
        max_length = int(max_length or DEFAULT_MAX_LENGTH)
    except (TypeError, ValueError):
        max_length = DEFAULT_MAX_LENGTH
    return {
        "dir": str(get_setting("kb.embedding_dir", "") or "").strip(),
        "max_length": max_length,
        "use_query_instruction": bool(get_setting("kb.query_instruction", True)),
    }


def model_files(dir_path: str) -> tuple[Path, Path]:
    root = Path(dir_path)
    return root / "onnx" / "model.onnx", root / "tokenizer.json"


def model_label(dir_path) -> str:
    """向量表 model 列写入的模型标识。"""
    if not dir_path:
        return ""
    p = Path(str(dir_path))
    return p.name or str(dir_path)


def current_model_label() -> str:
    cfg = current_config()
    return model_label(cfg["dir"]) if cfg["dir"] else ""


def check_model_ready() -> tuple[bool, str]:
    """轻量检查（不加载模型），供健康项与设置连通性校验使用。"""
    cfg = current_config()
    if not cfg["dir"]:
        return False, "未配置 kb.embedding_dir：请在设置页填写本地向量模型目录"
    model_path, tokenizer_path = model_files(cfg["dir"])
    missing = [str(p) for p in (model_path, tokenizer_path) if not p.exists()]
    if missing:
        return False, "模型文件缺失：" + "、".join(missing)
    return True, f"模型文件就绪：{cfg['dir']}"


class LocalEncoder:
    """一个 ONNX 编码器实例：构造时加载模型与分词器。"""

    def __init__(self, model_dir: str, max_length: int = DEFAULT_MAX_LENGTH,
                 use_query_instruction: bool = False) -> None:
        try:
            import numpy as np  # noqa: F401
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except Exception as exc:  # noqa: BLE001
            raise EmbedError(
                "KB_EMBED_FAILED",
                f"缺少向量化依赖：{type(exc).__name__}: {exc}；请安装 numpy、onnxruntime、tokenizers（见 kb_embed/README.md）",
            ) from exc

        root = Path(model_dir)
        model_path = root / "onnx" / "model.onnx"
        tokenizer_path = root / "tokenizer.json"
        for path in (model_path, tokenizer_path):
            if not path.exists():
                raise EmbedError("KB_EMBED_FAILED", f"缺少模型文件：{path}")

        self.model_dir = str(root)
        self.max_length = int(max_length)
        self.use_query_instruction = bool(use_query_instruction)
        try:
            self._session = ort.InferenceSession(
                str(model_path), providers=["CPUExecutionProvider"]
            )
            self._tokenizer = Tokenizer.from_file(str(tokenizer_path))
            self._tokenizer.enable_truncation(max_length=self.max_length)
            self._tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        except Exception as exc:  # noqa: BLE001
            raise EmbedError("KB_EMBED_FAILED", f"模型加载失败：{type(exc).__name__}: {exc}") from exc

        self._input_names = {item.name for item in self._session.get_inputs()}
        shape = self._session.get_outputs()[0].shape
        self.dim = int(shape[-1]) if isinstance(shape[-1], int) else 0

    def encode(self, texts: list, *, batch_size: int = 32, is_query: bool = False) -> list:
        """批量编码，返回 list[list[float]]，每行已做 L2 归一化。"""
        import numpy as np

        if not texts:
            return []
        payload = list(texts)
        if is_query and self.use_query_instruction:
            payload = [QUERY_INSTRUCTION + text for text in payload]

        vectors: list = []
        for start in range(0, len(payload), batch_size):
            batch = self._tokenizer.encode_batch(payload[start:start + batch_size])
            feeds = {
                "input_ids": np.array([item.ids for item in batch], dtype=np.int64),
                "attention_mask": np.array([item.attention_mask for item in batch], dtype=np.int64),
            }
            if "token_type_ids" in self._input_names:
                feeds["token_type_ids"] = np.zeros_like(feeds["input_ids"])
            try:
                output = self._session.run(None, feeds)[0]
            except Exception as exc:  # noqa: BLE001
                raise EmbedError("KB_EMBED_FAILED", f"编码失败：{type(exc).__name__}: {exc}") from exc

            block = output[:, 0] if output.ndim == 3 else output   # CLS pooling
            block = block.astype(np.float32)
            norms = np.linalg.norm(block, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            block = block / norms
            if not self.dim:
                self.dim = int(block.shape[1])
            vectors.extend(row.tolist() for row in block)

        return vectors


def get_encoder() -> LocalEncoder:
    """取（并缓存）编码器。缓存键是 (模型目录, 最大长度)。"""
    cfg = current_config()
    dir_path = cfg["dir"]
    if not dir_path:
        raise EmbedError("KB_EMBED_FAILED", "未配置 kb.embedding_dir：请在设置页填写本地向量模型目录")
    key = (dir_path, int(cfg["max_length"]))
    with _LOCK:
        hit = _ENCODERS.get(key)
        if hit is not None:
            hit.use_query_instruction = bool(cfg["use_query_instruction"])
            return hit
        encoder = LocalEncoder(
            dir_path,
            max_length=int(cfg["max_length"]),
            use_query_instruction=bool(cfg["use_query_instruction"]),
        )
        _ENCODERS[key] = encoder
        return encoder


def clear_cache() -> None:
    with _LOCK:
        _ENCODERS.clear()


def encoder_dim() -> int:
    """当前模型的向量维度（会加载模型；未配置/加载失败抛 EmbedError）。"""
    return int(get_encoder().dim or 0)


def encode_documents(texts) -> tuple[list, int, str]:
    """文档侧编码（不加查询指令）；返回 (vectors, dim, model_label)。"""
    enc = get_encoder()
    vectors = enc.encode(list(texts), is_query=False)
    return vectors, int(enc.dim or 0), model_label(enc.model_dir)


def encode_query(text) -> tuple[list, int, str]:
    """查询侧编码（按设置决定是否加指令前缀）；返回 (vector, dim, model_label)。"""
    enc = get_encoder()
    vectors = enc.encode([str(text)], is_query=True)
    return vectors[0], int(enc.dim or 0), model_label(enc.model_dir)

"""Small, optional RepoSim4Py embedding adapter.

The collector keeps GitHub and Crossref usable without this optional engine.  When
an exported RepoSim4Py encoder is configured, :func:`embed` uses the same
UniXCoder-AdvTest tokenizer framing and pooled ONNX output as the pinned local
analysis.  It loads model assets directly and never imports or executes a
repository, a pipeline script, or a model's custom code.
"""

from __future__ import annotations

import ast
import importlib
import os
import threading
from collections import OrderedDict
from importlib.util import find_spec
from pathlib import Path
from typing import Mapping, Sequence

from .paths import DATA

MAX_LENGTH = 512
VECTOR_SIZE = 768
_DEFAULT_ROOT = DATA / "reposim"
_CACHE_SIZE = 512
_TOKENS = {"<s>": 0, "<pad>": 1, "</s>": 2, "<encoder-only>": 6}


class RepoSimUnavailable(RuntimeError):
    """Raised when optional RepoSim4Py assets or runtime dependencies are absent."""


def _root() -> Path:
    value = os.getenv("IDEA_COLLECTOR_REPOSIM_ROOT", "").strip()
    return Path(value).expanduser() if value else _DEFAULT_ROOT


def _has_assets(root: Path) -> bool:
    encoder = root / "encoder"
    return all((encoder / name).is_file() for name in ("roberta.onnx", "tokenizer.json"))


def configured() -> bool:
    """Check files and packages without loading the tokenizer or ONNX runtime."""
    try:
        return _has_assets(_root()) and all(
            find_spec(pkg) is not None for pkg in ("numpy", "onnxruntime", "tokenizers")
        )
    except (ImportError, OSError, ValueError):
        return False


def _check_tokenizer(tokenizer):
    if any(tokenizer.token_to_id(token) != number for token, number in _TOKENS.items()):
        raise RepoSimUnavailable("RepoSim4Py tokenizer 与 UniXCoder-AdvTest 不匹配")


class _Engine:
    def __init__(self, root: Path):
        if not _has_assets(root):
            raise RepoSimUnavailable(
                "未找到 RepoSim4Py encoder，请检查 data/reposim 或 IDEA_COLLECTOR_REPOSIM_ROOT"
            )
        try:
            np = importlib.import_module("numpy")
            ort = importlib.import_module("onnxruntime")
            Tokenizer = importlib.import_module("tokenizers").Tokenizer
        except (ImportError, OSError) as exc:
            raise RepoSimUnavailable(
                "RepoSim4Py 需要安装 onnxruntime、tokenizers 和 numpy"
            ) from exc

        encoder = root / "encoder"
        self.tokenizer = Tokenizer.from_file(str(encoder / "tokenizer.json"))
        _check_tokenizer(self.tokenizer)
        options = ort.SessionOptions()
        options.intra_op_num_threads = min(4, os.cpu_count() or 1)
        providers = ["CPUExecutionProvider"]
        if "DmlExecutionProvider" in ort.get_available_providers():
            options.enable_mem_pattern = False
            options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            providers.insert(0, "DmlExecutionProvider")
        self.session = ort.InferenceSession(
            str(encoder / "roberta.onnx"), sess_options=options, providers=providers
        )
        if {item.name for item in self.session.get_inputs()} != {"ids", "mask"}:
            raise RepoSimUnavailable("RepoSim4Py encoder 需要 ids 和 mask 两个输入")
        self.root = root
        self.np = np
        self.cache: OrderedDict[tuple[int, ...], list[float]] = OrderedDict()
        self.lock = threading.Lock()

    def ids(self, text: str) -> tuple[int, ...]:
        encoded = self.tokenizer.encode(text, add_special_tokens=False)
        body = encoded.ids[: MAX_LENGTH - 4]
        return (0, 6, 2, *body, 2)

    def _batch(self, batch):
        width = max(map(len, batch))
        ids = self.np.full((len(batch), width), 1, dtype=self.np.int64)
        mask = self.np.zeros_like(ids)
        for index, key in enumerate(batch):
            ids[index, : len(key)] = key
            mask[index, : len(key)] = 1
        result = self.session.run(None, {"ids": ids, "mask": mask})[0]
        if result.shape != (len(batch), VECTOR_SIZE) or not self.np.isfinite(result).all():
            raise RepoSimUnavailable("RepoSim4Py encoder 返回向量格式无效")
        return result.tolist()

    def vectors(self, texts: Sequence[str]) -> list[list[float]]:
        keys = [self.ids(text) for text in texts]
        with self.lock:
            # Keep results per request so even a batch larger than the LRU is safe.
            output = {key: self.cache[key] for key in keys if key in self.cache}
            pending = sorted(set(keys) - set(self.cache.keys()), key=lambda key: (len(key), key))
            for start in range(0, len(pending), 8):
                batch = pending[start : start + 8]
                output.update(zip(batch, self._batch(batch)))
            for key in keys:
                self.cache[key] = output[key]
                self.cache.move_to_end(key)
                if len(self.cache) > _CACHE_SIZE:
                    self.cache.popitem(last=False)
        return [output[key].copy() for key in keys]


_engine: _Engine | None = None
_engine_lock = threading.Lock()


def _get_engine() -> _Engine:
    global _engine
    with _engine_lock:
        try:
            root = _root()
            if _engine is None or _engine.root != root:
                _engine = _Engine(root)
        except RepoSimUnavailable:
            raise
        except Exception as exc:
            # Optional native libraries use provider-specific exception classes.
            raise RepoSimUnavailable("RepoSim4Py encoder 无法启动") from exc
        return _engine


def available() -> bool:
    """Return whether the configured local encoder can be initialized."""

    try:
        _get_engine()
    except RepoSimUnavailable:
        return False
    return True


def embed(texts: Sequence[str]) -> list[list[float]]:
    """Embed public text in input order using the optional local encoder."""

    if isinstance(texts, (str, bytes)) or not isinstance(texts, Sequence):
        raise TypeError("texts 必须是字符串序列")
    if not all(isinstance(text, str) for text in texts):
        raise TypeError("texts 必须只包含字符串")
    if not texts:
        return []
    try:
        return _get_engine().vectors(texts)
    except RepoSimUnavailable:
        raise
    except Exception as exc:
        raise RepoSimUnavailable("RepoSim4Py 本地向量计算失败") from exc


def _python_parts(text: str) -> tuple[set[str], set[str]]:
    tree = ast.parse(text)
    docs: set[str] = set()
    code: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef, ast.ClassDef, ast.Module)):
            continue
        doc = ast.get_docstring(node)
        if doc is not None:
            docs.add(doc)
            node.body = node.body[1:]
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
            code.add(ast.unparse(node))
    return code, docs


def _requirements(text: str) -> set[str]:
    values: set[str] = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        values.add(line.split(" == ", 1)[0].split("==", 1)[0])
    return values


def extract(files: Mapping[str, str]) -> dict[str, list[str]]:
    """Extract RepoSim4Py's four text views from an in-memory public snapshot.

    ``files`` maps repository-relative names to UTF-8 text.  Parsing is local and
    data-only.  Invalid Python files are skipped, matching RepoSim4Py's behavior.
    """

    if not isinstance(files, Mapping):
        raise TypeError("files 必须是文件名到文本的映射")
    result = {key: set() for key in ("code", "doc", "requirement", "readme")}
    for name, text in files.items():
        if not isinstance(name, str) or not isinstance(text, str):
            raise TypeError("files 只能包含字符串文件名和文本")
        filename = name.replace("\\", "/").rsplit("/", 1)[-1].casefold()
        if filename.endswith(".py"):
            try:
                code, docs = _python_parts(text)
            except (SyntaxError, UnicodeError, RecursionError, ValueError):
                continue
            result["code"].update(code)
            result["doc"].update(docs)
        elif filename in ("readme.md", "readme.rst"):
            result["readme"].update(line.strip() for line in text.split("\n"))
        elif filename == "requirements.txt":
            result["requirement"].update(_requirements(text))
    return {key: sorted(values) for key, values in result.items()}

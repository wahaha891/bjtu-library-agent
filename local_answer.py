"""Optional offline extractive answering from a verified guide summary."""
from pathlib import Path
import re
from threading import Lock


class LocalAnswer:
    def __init__(self, filename):
        path = Path(filename)
        if (path.drive.startswith(("//", chr(92) * 2)) or path.suffix.lower() != ".gguf"
                or not path.is_file()):
            raise ValueError("Expected an existing local GGUF file")
        from llama_cpp import Llama
        self.engine = Llama(model_path=str(path.resolve()), n_ctx=1024, verbose=False)
        self.lock = Lock()

    def __call__(self, keywords, summary):
        # The user's free-form question never enters this adapter.
        prompt = ("根据主题，从资料里逐字选出最相关的一个完整句子，保留句号。"
                  "仅输出该句，不补充任何信息。\n主题：" + "、".join(keywords)
                  + "\n资料：" + summary + "\n摘录：")
        with self.lock:
            result = self.engine(prompt, max_tokens=160, temperature=0, stop=["\n"])
        return result["choices"][0]["text"].strip()


def enrich(result, model):
    """Never send metrics, errors or unverified material to a model."""
    if result.get("mode") != "retrieval" or result["status"] != "ok" or not result["refs"]:
        return result
    if model is None:
        return result
    summary = result["answer"]
    sentences = re.findall(r"[^。！？]+[。！？]", summary)
    if len(sentences) < 2:
        return result
    try:
        selection = model(result["keywords"], summary)
        if isinstance(selection, str) and selection in sentences:
            return dict(result, mode="model_extract", answer=selection)
    except Exception:
        pass
    return dict(result, model_notice="模型不可用或摘录未通过核对，已显示完整检索摘要。")

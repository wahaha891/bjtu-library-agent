"""Optional local BGE ONNX retrieval against a separate Chroma guide collection."""
from pathlib import Path
from threading import Lock


class Semantic:
    def __init__(self, directory, client, guides, campus_topics):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        root = Path(directory).resolve()
        self.np = np
        self.lock = Lock()
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        candidates = [root/"model_optimized.onnx",root/"model.onnx",root/"onnx"/"model.onnx"]
        path = next((f for f in candidates if f.is_file()), None)
        if path is None:
            raise ValueError("Local ONNX model not found")
        self.encoder = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.names = {n.name for n in self.encoder.get_inputs()}
        self.collections = {}
        for campus, topics in campus_topics.items():
            c = client.get_or_create_collection("guides_bge_v1_"+campus, metadata={"hnsw:space":"cosine"}, embedding_function=None)
            keys = sorted(topics)
            texts = [guides[k]["terms"].replace("|","，")+"。"+guides[k]["summary"] for k in keys]
            stale = set(c.get(include=[])["ids"]) - set(keys)
            if stale:
                c.delete(ids=sorted(stale))
            c.upsert(ids=keys, embeddings=[self.vector(s) for s in texts])
            self.collections[campus] = c

    def vector(self, text):
        with self.lock:
            seq = self.tokenizer.encode(text)
            feed = {name:self.np.asarray([data],dtype="int64") for name,data in
                    [("input_ids",seq.ids),("attention_mask",seq.attention_mask),("token_type_ids",seq.type_ids)]
                    if name in self.names}
            y = self.encoder.run(None, feed)[0]
            v = (y[0,0] if y.ndim == 3 else y[0])
            return (v / max(float(self.np.linalg.norm(v)), 1e-12)).tolist()

    def propose(self, question, campus):
        c = self.collections[campus]
        out = c.query(query_embeddings=[self.vector("为这个句子生成表示以用于检索相关文章："+question)],
                      n_results=min(2,c.count()),include=["distances"])
        keys,ds = out["ids"][0],out["distances"][0]
        if not keys or ds[0]>0.22 or (len(ds)>1 and ds[1]-ds[0]<0.035):
            return None
        return keys[0]

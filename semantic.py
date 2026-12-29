"""Optional local paraphrase check. Run this file once to fetch the pinned weights."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

CACHE = Path(__file__).with_name(".model")
BASE = ("https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall/"
        "resolve/a150876415327c80daeff35ca6f68f5ed8cf5c24/")
FILES = {
    "tokenizer.json": ("tokenizer.json", "5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964"),
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "21b14751a95520953bfcc607ceeb617de7cbeaeb6d60f4c8966716c743985337"),
}


def download():
    CACHE.mkdir(exist_ok=True)
    for name, (remote, digest) in FILES.items():
        path = CACHE / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        print("Downloading", name)
        with urlopen(BASE + remote, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected contents for {name}")
        path.write_bytes(data)
    print("Local paraphrase model ready.")


class Paraphrases:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        if not all((CACHE / name).is_file() for name in FILES):
            raise ValueError("Run python semantic.py first to download the optional model.")
        self.tokenizer = Tokenizer.from_file(str(CACHE / "tokenizer.json"))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(CACHE / "model.onnx"), options,
                                           providers=["CPUExecutionProvider"])

    def scores(self, premise, hypothesis):
        import numpy as np

        pair = self.tokenizer.encode(premise, hypothesis)
        if len(pair.ids) > 512:
            return 0.0, 0.0  # Never drop a possible condition by truncating.
        inputs = {"input_ids": np.array([pair.ids], dtype=np.int64),
                  "attention_mask": np.array([pair.attention_mask], dtype=np.int64)}
        logits = self.session.run(None, inputs)[0][0]
        weights = np.exp(logits - logits.max())
        # Model label order: contradiction, entailment, neutral.
        probabilities = weights / weights.sum()
        return float(probabilities[1]), float(probabilities[0])

    def score(self, premise, hypothesis):
        return self.scores(premise, hypothesis)[0]

    def __call__(self, source, claim):
        return self.score(source, claim) >= 0.95 and self.score(claim, source) >= 0.95


if __name__ == "__main__":
    download()

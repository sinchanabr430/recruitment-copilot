"""AI embedding generator (Milestone 2).

Turns text (a candidate profile or a job posting) into a fixed-length vector so that similar
documents point in similar directions. Two interchangeable back-ends:

* ``HashingEmbedder``   default. Offline, deterministic, no model download. Words, word pairs and
                        character n-grams are hashed into a 1024-dimension vector, and every skill found
                        in the text is expanded with the skills it implies and its related-skill group
                        (React ~ Angular, TensorFlow ~ PyTorch, MySQL ~ PostgreSQL ...). That expansion is what
                        makes two different-looking texts land close together.
* ``TransformerEmbedder`` optional neural model (sentence-transformers, ``all-MiniLM-L6-v2``). Used only when
                        the package is installed and ``RC_EMBEDDINGS=transformer`` is set; otherwise the
                        hashing back-end is used.
"""
from __future__ import annotations

import hashlib
import logging
import math
import os
import re
from collections import Counter
from functools import lru_cache
from typing import Iterable, List

import numpy as np

from src.matching.relations import IMPLIES, RELATED_GROUPS
from src.parsing.skills import get_skill_extractor

logger = logging.getLogger(__name__)

_WORD = re.compile(r"[a-z][a-z+#.\-]{1,}")
_STOP = set("""a an and are as at be by for from has have in into is it its of on or our that the their this to
we will with you your who what when where which while using use used work works working strong good able
experience years year role team company looking join must should can new""".split())

_IMPLIES_L = {k.lower(): [v.lower() for v in vals] for k, vals in IMPLIES.items()}
_GROUP_OF = {}
for _i, _g in enumerate(RELATED_GROUPS):
    for _s in _g:
        _GROUP_OF.setdefault(_s.lower(), []).append(f"group_{_i}")


def _slot(token: str, dim: int):
    """Stable hash -> (index, sign). Python's built-in hash() is randomised per run, so md5 is used."""
    h = hashlib.md5(token.encode("utf-8")).digest()
    return int.from_bytes(h[:4], "little") % dim, (1.0 if h[4] & 1 else -1.0)


class HashingEmbedder:
    name = "hashing-1024"
    dim = 1024
    scale = 0.60            # cosine value treated as a "full" semantic match when converting to 0..1

    def _tokens(self, text: str) -> Counter:
        text = text or ""
        counts: Counter = Counter()
        words = [w.strip(".-") for w in _WORD.findall(text.lower())]
        words = [w for w in words if len(w) > 1 and w not in _STOP]
        for w in words:
            counts[f"w:{w}"] += 1.0
            if len(w) >= 5:                                   # character trigrams tolerate spelling variants
                for i in range(len(w) - 2):
                    counts[f"c:{w[i:i + 3]}"] += 0.15
        for a, b in zip(words, words[1:]):
            counts[f"b:{a}_{b}"] += 0.5
        for skill in get_skill_extractor().find(text, include_restricted=True):
            key = skill.lower()
            counts[f"s:{key}"] += 3.0                          # an explicit skill is the strongest signal
            for implied in _IMPLIES_L.get(key, ()):
                counts[f"s:{implied}"] += 2.0
            for group in _GROUP_OF.get(key, ()):
                counts[f"g:{group}"] += 1.5
        return counts

    def encode(self, texts: Iterable[str]) -> np.ndarray:
        rows = []
        for text in texts:
            vec = np.zeros(self.dim, dtype=np.float64)
            for token, weight in self._tokens(text).items():
                idx, sign = _slot(token, self.dim)
                vec[idx] += sign * (1.0 + math.log(weight)) if weight >= 1 else sign * weight
            norm = np.linalg.norm(vec)
            rows.append(vec / norm if norm else vec)
        return np.vstack(rows) if rows else np.zeros((0, self.dim))


class TransformerEmbedder:
    name = "sentence-transformers/all-MiniLM-L6-v2"
    scale = 0.75

    def __init__(self):
        from sentence_transformers import SentenceTransformer      # optional dependency
        self._model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        self.dim = int(self._model.get_sentence_embedding_dimension())

    def encode(self, texts: Iterable[str]) -> np.ndarray:
        return np.asarray(self._model.encode(list(texts), normalize_embeddings=True), dtype=np.float64)


@lru_cache(maxsize=1)
def get_embedder():
    if os.environ.get("RC_EMBEDDINGS", "").lower() == "transformer":
        try:
            return TransformerEmbedder()
        except Exception as exc:                                   # missing package, no internet, ...
            logger.warning("Transformer embeddings unavailable (%s); using the built-in embedder.", exc)
    return HashingEmbedder()


def embed_texts(texts: List[str]) -> np.ndarray:
    return get_embedder().encode(texts)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity of two (already normalised) vectors, clipped to 0..1."""
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return max(0.0, min(1.0, float(np.dot(a, b)) / denom)) if denom else 0.0
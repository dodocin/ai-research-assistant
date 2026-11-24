"""The default embedder: a local model via fastembed (ONNX runtime).

No API key, no network at inference time, nothing leaves the machine. fastembed
runs the model through ONNX, so we avoid the multi-gigabyte PyTorch install that
``sentence-transformers`` pulls in. The model file (~130 MB for bge-small) is
downloaded and cached on first use.

``BAAI/bge-small-en-v1.5`` outputs 384-dimensional vectors — which is why the
``chunks.embedding`` column is ``Vector(384)``.
"""

from radar.db.models import EMBEDDING_DIMENSION
from radar.embed.base import Embedder

# Known output sizes, so we can validate against the DB column up front.
_DIMENSIONS: dict[str, int] = {
    "BAAI/bge-small-en-v1.5": 384,
}


class FastEmbedEmbedder(Embedder):
    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        dimension = _DIMENSIONS.get(model_name, EMBEDDING_DIMENSION)
        if dimension != EMBEDDING_DIMENSION:
            raise ValueError(
                f"{model_name} produces {dimension}-d vectors, but the chunks column "
                f"is Vector({EMBEDDING_DIMENSION}). Change the model or add a migration."
            )
        self.model_name = model_name
        self.dimension = dimension
        self._model: object | None = None  # loaded lazily on first embed

    def _ensure_model(self) -> None:
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        self._ensure_model()
        assert self._model is not None
        # fastembed returns a generator of numpy arrays; make them plain floats.
        return [[float(x) for x in vector] for vector in self._model.embed(texts)]  # type: ignore[attr-defined]

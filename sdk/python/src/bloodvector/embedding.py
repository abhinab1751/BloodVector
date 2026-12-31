"""Ready-made local embedding model. Needs the optional semantic install."""

from pathlib import Path

_REPO = "minishlab/potion-base-8M"
# A full commit hash keeps vectors comparable over time and lets cached files load offline.
_REVISION = "bf8b056651a2c21b8d2565580b8569da283cab23"
_FILES = ("config.json", "tokenizer.json", "model.safetensors")


class LocalEmbedding:
    """English sentence embeddings computed on this machine.

    The first use downloads about 31 MB from Hugging Face into its local cache.
    Later uses need no network. Text is never sent anywhere.
    """

    model_id = f"{_REPO}@{_REVISION}"

    def __init__(self):
        try:
            from huggingface_hub import hf_hub_download
            from model2vec import StaticModel
        except ImportError as exc:
            raise ImportError(
                "LocalEmbedding needs the optional semantic install. From the repository "
                "root run: python3 -m pip install -e './sdk/python[semantic]'"
            ) from exc
        paths = [Path(hf_hub_download(_REPO, name, revision=_REVISION)) for name in _FILES]
        self._model = StaticModel.from_pretrained(paths[0].parent)

    def __call__(self, text: str) -> list[float]:
        # The model's default would silently ignore everything after 512 tokens.
        vector = self._model.encode(text, max_length=None).tolist()
        if not any(vector):
            raise ValueError("the embedding model does not recognize anything in this text")
        return vector

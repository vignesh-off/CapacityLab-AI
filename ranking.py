"""Local MiniLM retrieval using the Hugging Face Transformers API."""

from functools import lru_cache

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


@lru_cache(maxsize=1)
def load():
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(min(torch.get_num_threads(), 2))
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL, revision=REV, local_files_only=True
    )
    model = AutoModel.from_pretrained(
        MODEL,
        revision=REV,
        local_files_only=True,
        use_safetensors=True,
        trust_remote_code=False,
    )
    return tokenizer, model.eval()


def embed(texts):
    import torch

    tokenizer, model = load()
    tokens = tokenizer(
        texts, padding=True, truncation=True, max_length=256, return_tensors="pt"
    )
    with torch.inference_mode():
        hidden = model(**tokens).last_hidden_state
        mask = tokens["attention_mask"].unsqueeze(-1)
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
        return torch.nn.functional.normalize(pooled, dim=1)

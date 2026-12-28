from huggingface_hub import snapshot_download

from ranking import MODEL, REV

if __name__ == "__main__":
    print(
        snapshot_download(
            MODEL,
            revision=REV,
            allow_patterns=[
                "config.json",
                "model.safetensors",
                "tokenizer_config.json",
                "tokenizer.json",
                "vocab.txt",
                "special_tokens_map.json",
            ],
            max_workers=3,
        )
    )

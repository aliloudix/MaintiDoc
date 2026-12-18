from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from backend.config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP
)


class BGEM3Tokenizer:

    MODEL_NAME = "BAAI/bge-m3"

    def __init__(self):

        tokenizer_path = hf_hub_download(
            repo_id=self.MODEL_NAME,
            filename="tokenizer.json"
        )

        self.tokenizer = Tokenizer.from_file(
            tokenizer_path
        )

        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()

        self.chunk_size = CHUNK_SIZE
        self.chunk_overlap = CHUNK_OVERLAP

        if self.chunk_size <= 0:
            raise ValueError(
                "Chunk size invalide."
            )

        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError(
                "Chunk overlap invalide."
            )

    def encode(self, text: str) -> list[int]:

        return self.tokenizer.encode(
            text,
            add_special_tokens=False
        ).ids

    def decode(self, token_ids: list[int]) -> str:

        return self.tokenizer.decode(
            token_ids,
            skip_special_tokens=False
        )

    def count_tokens(self, text: str) -> int:

        return len(
            self.tokenizer.encode(
                text,
                add_special_tokens=True
            ).ids
        )

    def get_offsets(
        self,
        text: str
    ) -> list[tuple[int, int]]:

        return self.tokenizer.encode(
            text,
            add_special_tokens=False
        ).offsets
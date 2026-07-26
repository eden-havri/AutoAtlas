from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator

from preprocess.models import IngestionBatch, SourceSpec


class SourceAdapter(ABC):
    def __init__(self, spec: SourceSpec, raw_path: Path, chunk_size: int = 25_000) -> None:
        self.spec = spec
        self.raw_path = raw_path
        self.chunk_size = chunk_size

    @abstractmethod
    def batches(self) -> Iterator[IngestionBatch]:
        raise NotImplementedError

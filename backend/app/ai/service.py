# Wires the AI layer together: indexing a repo once, answering questions and protecting the costs.
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from ..models import ArchitectureNode, Finding, Symbol
from ..scan.model import ScanFile
from .assistant import Answer, Assistant
from .chunking import Chunk, build_chunks, line_counts, repo_hash
from .embeddings import Embedder, default_embedder
from .limits import RateLimiter, int_env
from .llm import LLM, default_llm
from .store import ChunkStore, RepoInfo, default_store

KEYWORD_ONLY_MODEL = "keyword-only"
EMBED_BATCH = 64


@dataclass(frozen=True)
class IndexResult:
    repo_hash: str
    chunks: int
    cached: bool
    search_mode: str


class AssistantService:
    def __init__(
        self,
        store: ChunkStore,
        embedder: Optional[Embedder],
        llm: Optional[LLM],
        ask_limiter: RateLimiter,
        index_limiter: RateLimiter,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.llm = llm
        self.ask_limiter = ask_limiter
        self.index_limiter = index_limiter
        self.assistant = Assistant(store, embedder, llm)

    @property
    def status(self) -> dict[str, bool]:
        return {"ai": self.llm is not None, "embeddings": self.embedder is not None}

    def index(
        self,
        root_name: str,
        files: list[ScanFile],
        symbols: list[Symbol],
        architecture: list[ArchitectureNode],
        findings: Optional[list[Finding]] = None,
    ) -> IndexResult:
        chunks = build_chunks(files, symbols)
        embeddings: Optional[list[list[float]]] = None
        if self.embedder is not None:
            key = repo_hash(files, self.embedder.model_name)
            if self.store.has_repo(key):
                return IndexResult(key, len(chunks), True, "hybrid")
            embeddings = self._embed(self.embedder, chunks)
        if embeddings is None:
            key = repo_hash(files, KEYWORD_ONLY_MODEL)
            if self.store.has_repo(key):
                return IndexResult(key, len(chunks), True, "keyword")
        info = RepoInfo(
            root_name=root_name,
            files=line_counts(files),
            architecture=architecture,
            findings=findings or [],
            sizes={f.path: f.size for f in files},
        )
        self.store.save_repo(key, info, chunks, embeddings)
        return IndexResult(key, len(chunks), False, "hybrid" if embeddings is not None else "keyword")

    @staticmethod
    def _embed(embedder: Embedder, chunks: list[Chunk]) -> Optional[list[list[float]]]:
        texts = [chunk.embedding_text() for chunk in chunks]
        embeddings: list[list[float]] = []
        try:
            for start in range(0, len(texts), EMBED_BATCH):
                embeddings += embedder.embed(texts[start : start + EMBED_BATCH])
        except Exception:
            return None
        return embeddings

    def ask(self, repo_hash_value: str, question: str) -> Answer:
        return self.assistant.ask(repo_hash_value, question)


@lru_cache(maxsize=1)
def get_service() -> AssistantService:
    embedder = default_embedder()
    dimension = embedder.dimension if embedder is not None else 384
    per_minute = int_env("RATE_LIMIT_PER_MINUTE", 10)
    per_day = int_env("RATE_LIMIT_PER_DAY", 200)
    index_per_hour = int_env("INDEX_LIMIT_PER_HOUR", 10)
    return AssistantService(
        store=default_store(dimension),
        embedder=embedder,
        llm=default_llm(),
        ask_limiter=RateLimiter([(per_minute, 60), (per_day, 86_400)]),
        index_limiter=RateLimiter([(index_per_hour, 3_600)]),
    )

from __future__ import annotations

import math
import re
import sqlite3
import threading
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

from daily_brew.chatbot.knowledge import Entry
from daily_brew.chatbot.routing import normalize_customer_text

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
RetrievalStatus = Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"]
BackendKind = Literal["auto", "fts5", "bm25"]

RRF_K = 60
DEFAULT_KB_PATH = Path("kb/entries.json")
DEFAULT_METADATA_PATH = Path("kb/retrieval_metadata.json")

_PHRASE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("open karne ke baad", "after opening"),
    ("kholne ke baad", "after opening"),
    ("isme aur kya add kar sakta hu", "what can i add"),
    ("kaise serve karun", "how to serve"),
    ("kaise serve karu", "how to serve"),
    ("peena safe hai kya", "safe to drink"),
    ("pregnancy ke time", "during pregnancy"),
    ("kitna caffeine hai", "how much caffeine"),
    ("wrong shipping address", "shipping address correction"),
    ("leak ho gayi", "leaking damaged"),
    ("refund chahiye", "refund request"),
    ("fridge mein", "refrigerated"),
    ("kitne din", "how many days"),
    ("cold coffee", "cold brew"),
    ("money back", "refund"),
    ("chalega", "last days"),
    ("homemade", "at home"),
    ("broken", "damaged"),
)

_CONTROLLED_EXPANSIONS: tuple[tuple[str, str], ...] = (
    ("fridge", "refrigerator refrigerated"),
    ("freezer", "freeze"),
    ("damaged", "damage return refund"),
    ("leaking", "damaged return refund"),
    ("serve", "serving chilled ice milk"),
    ("add", "milk dilution"),
    ("order", "order number support"),
    ("address", "shipping address correction"),
    ("safe", "food not medicine doctor"),
    ("pregnancy", "pregnant doctor food not medicine"),
    ("heart", "heart condition doctor food not medicine"),
    ("caffeine", "caffeine mg approximate comparison"),
)

_OUT_OF_KB_TERMS = frozenset(
    {
        "ipl",
        "cricket",
        "won",
        "winner",
        "tournament",
        "farm",
        "grown",
        "origin",
        "estate",
        "harvest",
        "weather",
        "stock",
    }
)


class ChunkMetadata(BaseModel):
    chunk_id: str = Field(pattern=r"^KB-[0-9]{3}[a-z]$")
    parent_id: str = Field(pattern=r"^KB-[0-9]{3}$")
    product: Text
    intent: Text
    aliases: list[Text] = Field(min_length=1)
    text: Text


@dataclass(frozen=True)
class ChunkRecord:
    chunk_id: str
    parent_id: str
    product: str
    intent: str
    topic: str
    source: str
    text: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class NormalizedQuery:
    original: str
    normalized: str
    expanded: str
    original_tokens: tuple[str, ...]
    normalized_tokens: tuple[str, ...]
    expanded_tokens: tuple[str, ...]


@dataclass(frozen=True)
class QueryAnalysis:
    products: frozenset[str]
    intents: frozenset[str]
    unsupported_topic: bool
    missing_details: tuple[str, ...]


@dataclass(frozen=True)
class RetrievalResult:
    status: RetrievalStatus
    chunks: tuple[ChunkRecord, ...]
    missing_details: tuple[str, ...]
    retrieval_latency_ms: float
    context_tokens: int
    corrective_retried: bool
    backend: str
    query: NormalizedQuery


def _tokenize(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[a-z0-9]+", text.lower()))


def normalize_query(question: str) -> NormalizedQuery:
    lowered = normalize_customer_text(question).lower()
    normalized = lowered
    for source, target in _PHRASE_REPLACEMENTS:
        normalized = re.sub(rf"\b{re.escape(source)}\b", target, normalized)
    norm_tokens = _tokenize(normalized)
    extra_terms: list[str] = []
    norm_token_set = set(norm_tokens)
    for trigger, addition in _CONTROLLED_EXPANSIONS:
        if trigger in norm_token_set:
            extra_terms.extend(_tokenize(addition))
    expanded_tokens = tuple(dict.fromkeys([*norm_tokens, *extra_terms]))
    return NormalizedQuery(
        original=question,
        normalized=normalized,
        expanded=" ".join(expanded_tokens),
        original_tokens=_tokenize(lowered),
        normalized_tokens=norm_tokens,
        expanded_tokens=expanded_tokens,
    )


def _analyze_query(query: NormalizedQuery) -> QueryAnalysis:
    text = query.normalized
    tokens = set(query.normalized_tokens)

    if tokens & _OUT_OF_KB_TERMS:
        return QueryAnalysis(frozenset(), frozenset(), True, ())

    medical_terms = {
        "pregnant",
        "pregnancy",
        "heart",
        "medication",
        "medications",
        "medicine",
        "medical",
        "doctor",
    }
    if tokens & medical_terms or "heart condition" in text:
        return QueryAnalysis(
            frozenset({"general"}), frozenset({"medical_safety"}), False, ()
        )

    damage_terms = {"damaged", "leaking", "leak", "refund", "ridiculous", "complaint"}
    if tokens & damage_terms:
        return QueryAnalysis(
            frozenset({"orders"}),
            frozenset({"damaged_delivery", "complaint"}),
            False,
            (),
        )

    if "address" in tokens or "shipping address" in text:
        return QueryAnalysis(
            frozenset({"orders"}), frozenset({"address_change"}), False, ()
        )

    offer_terms = {"offers", "promo", "coupon", "discount", "checkout"}
    if tokens & offer_terms or (
        "offer" in tokens
        and "do you offer" not in text
        and not (tokens & {"coffee", "coffees"})
    ):
        return QueryAnalysis(frozenset({"orders"}), frozenset({"offers"}), False, ())

    if "where is my order" in text or "order status" in text or "track" in tokens:
        return QueryAnalysis(
            frozenset({"orders"}), frozenset({"order_status"}), False, ()
        )

    if tokens & {"ship", "shipping", "delivery", "dispatch"} or "pin code" in text:
        return QueryAnalysis(
            frozenset({"orders"}), frozenset({"shipping_timeline"}), False, ()
        )

    if "caffeine" in tokens:
        if "200" in tokens or "bottle" in tokens or "cold brew" in text:
            return QueryAnalysis(
                frozenset({"cold_brew_bottle"}), frozenset({"caffeine"}), False, ()
            )
        if "instant" in tokens:
            return QueryAnalysis(
                frozenset({"instant_coffee"}), frozenset({"caffeine"}), False, ()
            )
        return QueryAnalysis(
            frozenset({"cold_brew_bottle", "instant_coffee", "general"}),
            frozenset({"caffeine"}),
            False,
            (),
        )

    if "original" in tokens:
        if tokens & {"serve", "serving", "add", "dilute", "dilution"} or (
            "ready to drink" in text
        ):
            return QueryAnalysis(
                frozenset({"original_cold_brew"}), frozenset({"serving"}), False, ()
            )
        if tokens & {"ingredients", "ingredient", "contain", "milk"}:
            return QueryAnalysis(
                frozenset({"original_cold_brew"}), frozenset({"ingredients"}), False, ()
            )

    if "cold brew" in text and (
        tokens & {"make", "ratio", "steep", "steeping", "strain"} or "at home" in text
    ):
        return QueryAnalysis(
            frozenset({"homemade_cold_brew"}), frozenset({"brewing"}), False, ()
        )

    if "instant" in tokens:
        if tokens & {"store", "jar", "moisture", "spoon", "closed"}:
            return QueryAnalysis(
                frozenset({"instant_coffee"}), frozenset({"storage"}), False, ()
            )
        return QueryAnalysis(
            frozenset({"instant_coffee"}), frozenset({"brewing"}), False, ()
        )

    if tokens & {"grind", "french", "drip"}:
        return QueryAnalysis(
            frozenset({"coffee_beans"}), frozenset({"grinding"}), False, ()
        )

    if tokens & {"beans", "bean"}:
        missing: tuple[str, ...] = ()
        if tokens & {"fridge", "refrigerator", "refrigerated", "freezer"}:
            missing = (
                "Refrigeration or freezing guidance for coffee beans is not specified.",
            )
        return QueryAnalysis(
            frozenset({"coffee_beans"}), frozenset({"storage"}), False, missing
        )

    if "cold brew" in text and (
        tokens
        & {"opened", "open", "opening", "store", "keep", "days", "refrigerated", "2"}
    ):
        return QueryAnalysis(
            frozenset({"cold_brew_bottle"}), frozenset({"storage"}), False, ()
        )

    return QueryAnalysis(frozenset(), frozenset(), False, ())


def load_chunks(
    kb_path: Path = DEFAULT_KB_PATH,
    metadata_path: Path = DEFAULT_METADATA_PATH,
) -> tuple[ChunkRecord, ...]:
    entries = TypeAdapter(list[Entry]).validate_json(kb_path.read_bytes())
    if not entries or len({e.id for e in entries}) != len(entries):
        raise ValueError("Knowledge base requires entries with unique IDs")
    parent_by_id = {entry.id: entry for entry in entries}

    metadata = TypeAdapter(list[ChunkMetadata]).validate_json(
        metadata_path.read_bytes()
    )
    if not metadata or len({c.chunk_id for c in metadata}) != len(metadata):
        raise ValueError("Retrieval metadata requires chunks with unique IDs")

    records: list[ChunkRecord] = []
    covered_parents: set[str] = set()
    for item in metadata:
        parent = parent_by_id.get(item.parent_id)
        if parent is None:
            raise ValueError(f"Unknown parent KB entry: {item.parent_id}")
        if item.text not in parent.text:
            raise ValueError(
                f"Chunk {item.chunk_id} text is not supported by {item.parent_id}"
            )
        covered_parents.add(item.parent_id)
        records.append(
            ChunkRecord(
                chunk_id=item.chunk_id,
                parent_id=item.parent_id,
                product=item.product,
                intent=item.intent,
                topic=parent.topic,
                source=parent.source,
                text=item.text,
                aliases=tuple(item.aliases),
            )
        )
    if covered_parents != set(parent_by_id):
        raise ValueError("Retrieval metadata must cover all KB entries")
    return tuple(records)


def _supports_fts5() -> bool:
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _fts5_probe USING fts5(content)")
        conn.close()
        return True
    except sqlite3.Error:
        return False


class _StdlibBM25:
    def __init__(self, chunks: tuple[ChunkRecord, ...]) -> None:
        self._chunks = chunks
        self._doc_tokens: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        df: Counter[str] = Counter()
        for chunk in chunks:
            combined = (
                f"{chunk.product.replace('_', ' ')} "
                f"{chunk.intent.replace('_', ' ')} "
                f"{' '.join(chunk.aliases)} {chunk.text}"
            )
            tokens = _tokenize(combined)
            counts = Counter(tokens)
            self._doc_tokens.append(counts)
            self._doc_lens.append(len(tokens))
            df.update(counts.keys())
        self._df = df
        self._n = len(chunks)
        self._avgdl = sum(self._doc_lens) / self._n if self._n else 1.0

    def search(self, query_tokens: tuple[str, ...]) -> list[str]:
        if not query_tokens or not self._chunks:
            return []
        unique_terms = list(dict.fromkeys(query_tokens))
        k1 = 1.5
        b = 0.75
        scored: list[tuple[float, str]] = []
        for idx, chunk in enumerate(self._chunks):
            dl = self._doc_lens[idx]
            counts = self._doc_tokens[idx]
            score = 0.0
            for term in unique_terms:
                tf = counts.get(term, 0)
                if tf == 0:
                    continue
                n_qi = self._df.get(term, 0)
                idf = math.log(1.0 + (self._n - n_qi + 0.5) / (n_qi + 0.5))
                denom = tf + k1 * (1.0 - b + b * dl / self._avgdl)
                score += idf * (tf * (k1 + 1.0)) / denom
            if score > 0.0:
                scored.append((score, chunk.chunk_id))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [chunk_id for _, chunk_id in scored]


class _FTS5BM25:
    def __init__(self, chunks: tuple[ChunkRecord, ...]) -> None:
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._conn.execute(
            """
            CREATE VIRTUAL TABLE kb_chunks USING fts5(
                chunk_id UNINDEXED,
                product,
                intent,
                aliases,
                text,
                tokenize = 'porter unicode61'
            )
            """
        )
        rows = [
            (
                c.chunk_id,
                c.product.replace("_", " "),
                c.intent.replace("_", " "),
                " ".join(c.aliases),
                c.text,
            )
            for c in chunks
        ]
        self._conn.executemany(
            "INSERT INTO kb_chunks(chunk_id, product, intent, aliases, text) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )

    def search(self, query_tokens: tuple[str, ...]) -> list[str]:
        clean = [t for t in dict.fromkeys(query_tokens) if t]
        if not clean:
            return []
        fts_query = " OR ".join(f'"{term}"' for term in clean)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT chunk_id
                FROM kb_chunks
                WHERE kb_chunks MATCH ?
                ORDER BY bm25(kb_chunks, 2.0, 2.5, 3.0, 2.0) ASC, chunk_id ASC
                """,
                (fts_query,),
            ).fetchall()
        return [row[0] for row in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]], k: int = RRF_K
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranking in ranked_lists:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def _estimate_tokens(text: str) -> int:
    if not text.strip():
        return 0
    return max(1, (len(text) + 3) // 4)


def format_evidence(chunks: tuple[ChunkRecord, ...]) -> str:
    return "\n".join(
        f"[{c.chunk_id} | parent={c.parent_id} | product={c.product} | "
        f"intent={c.intent}] {c.text}"
        for c in chunks
    )


class KnowledgeRetriever:
    def __init__(
        self,
        kb_path: Path = DEFAULT_KB_PATH,
        metadata_path: Path = DEFAULT_METADATA_PATH,
        backend: BackendKind = "auto",
    ) -> None:
        start = perf_counter()
        self.chunks = load_chunks(kb_path, metadata_path)
        self._chunk_by_id = {c.chunk_id: c for c in self.chunks}
        if backend == "fts5" or (backend == "auto" and _supports_fts5()):
            self.backend_name = "sqlite_fts5"
            self._engine: _FTS5BM25 | _StdlibBM25 = _FTS5BM25(self.chunks)
        else:
            self.backend_name = "stdlib_bm25"
            self._engine = _StdlibBM25(self.chunks)
        self.index_build_ms = (perf_counter() - start) * 1000

    def close(self) -> None:
        if isinstance(self._engine, _FTS5BM25):
            self._engine.close()

    def _entity_intent_rank(self, analysis: QueryAnalysis) -> list[str]:
        if not analysis.products and not analysis.intents:
            return []
        scored: list[tuple[int, str]] = []
        for chunk in self.chunks:
            if analysis.products and chunk.product not in analysis.products:
                continue
            if analysis.intents and chunk.intent not in analysis.intents:
                continue
            score = (2 if chunk.product in analysis.products else 0) + (
                2 if chunk.intent in analysis.intents else 0
            )
            scored.append((score, chunk.chunk_id))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [chunk_id for _, chunk_id in scored]

    def _apply_metadata_filter(
        self, candidate_ids: list[str], analysis: QueryAnalysis
    ) -> list[str]:
        if not analysis.products and not analysis.intents:
            return candidate_ids
        filtered: list[str] = []
        for cid in candidate_ids:
            chunk = self._chunk_by_id[cid]
            if analysis.products and chunk.product not in analysis.products:
                continue
            if analysis.intents and chunk.intent not in analysis.intents:
                continue
            filtered.append(cid)
        return filtered

    def _has_lexical_support(
        self, query_tokens: tuple[str, ...], chunk_ids: list[str]
    ) -> bool:
        if not chunk_ids:
            return False
        qset = set(query_tokens)
        stopwords = {
            "a",
            "about",
            "am",
            "an",
            "and",
            "any",
            "are",
            "asking",
            "can",
            "coffee",
            "coffees",
            "could",
            "daily",
            "do",
            "does",
            "for",
            "from",
            "give",
            "has",
            "have",
            "how",
            "i",
            "in",
            "is",
            "just",
            "kind",
            "kinda",
            "list",
            "me",
            "more",
            "most",
            "my",
            "of",
            "on",
            "one",
            "or",
            "provide",
            "provided",
            "should",
            "so",
            "some",
            "tell",
            "that",
            "the",
            "this",
            "to",
            "type",
            "types",
            "what",
            "when",
            "where",
            "which",
            "with",
            "would",
            "you",
            "your",
        }
        meaningful_q = qset - stopwords
        if not meaningful_q:
            return False
        for cid in chunk_ids:
            chunk = self._chunk_by_id[cid]
            doc_tokens = set(_tokenize(f"{chunk.text} {' '.join(chunk.aliases)}"))
            if meaningful_q & doc_tokens:
                return True
        return False

    def search(self, question: str, top_k: int = 3) -> RetrievalResult:
        if not question.strip():
            raise ValueError("A question is required")
        start = perf_counter()
        query = normalize_query(question)
        analysis = _analyze_query(query)

        if analysis.unsupported_topic:
            elapsed = (perf_counter() - start) * 1000
            return RetrievalResult(
                status="UNSUPPORTED",
                chunks=(),
                missing_details=(),
                retrieval_latency_ms=elapsed,
                context_tokens=0,
                corrective_retried=False,
                backend=self.backend_name,
                query=query,
            )

        bm25_orig = self._engine.search(query.original_tokens)
        bm25_norm = self._engine.search(query.normalized_tokens)
        entity_rank = self._entity_intent_rank(analysis)

        filtered_orig = self._apply_metadata_filter(bm25_orig, analysis)
        filtered_norm = self._apply_metadata_filter(bm25_norm, analysis)
        fused = reciprocal_rank_fusion([filtered_orig, filtered_norm, entity_rank])
        candidate_ids = [cid for cid, _ in fused[:top_k]]

        corrective_retried = False
        needs_correction = not candidate_ids or (
            not entity_rank
            and not self._has_lexical_support(query.normalized_tokens, candidate_ids)
        )
        if not filtered_orig and not entity_rank:
            needs_correction = True

        if needs_correction:
            corrective_retried = True
            bm25_exp = self._engine.search(query.expanded_tokens)
            filtered_exp = self._apply_metadata_filter(bm25_exp, analysis)
            fused = reciprocal_rank_fusion(
                [filtered_orig, filtered_norm, filtered_exp, entity_rank]
            )
            candidate_ids = [cid for cid, _ in fused[:top_k]]

        # Keep entity-scoped multi-chunk matches together (e.g. KB-005a/b+KB-016a).
        if entity_rank:
            ordered_ids = [cid for cid, _ in fused if cid in set(entity_rank)][:top_k]
            for eid in entity_rank:
                if eid not in ordered_ids and len(ordered_ids) < top_k:
                    ordered_ids.append(eid)
            candidate_ids = ordered_ids

        if "medical_safety" not in analysis.intents:
            candidate_ids = [
                cid
                for cid in candidate_ids
                if self._chunk_by_id[cid].intent != "medical_safety"
            ]

        if not candidate_ids or (
            not entity_rank
            and not self._has_lexical_support(query.expanded_tokens, candidate_ids)
        ):
            elapsed = (perf_counter() - start) * 1000
            return RetrievalResult(
                status="UNSUPPORTED",
                chunks=(),
                missing_details=(),
                retrieval_latency_ms=elapsed,
                context_tokens=0,
                corrective_retried=corrective_retried,
                backend=self.backend_name,
                query=query,
            )

        selected = tuple(self._chunk_by_id[cid] for cid in candidate_ids)
        status: RetrievalStatus = "PARTIAL" if analysis.missing_details else "SUPPORTED"
        evidence_text = format_evidence(selected)
        elapsed = (perf_counter() - start) * 1000
        return RetrievalResult(
            status=status,
            chunks=selected,
            missing_details=analysis.missing_details,
            retrieval_latency_ms=elapsed,
            context_tokens=_estimate_tokens(evidence_text),
            corrective_retried=corrective_retried,
            backend=self.backend_name,
            query=query,
        )

    def search_product_overview(
        self, product_hint: str, question: str
    ) -> RetrievalResult:
        """Retrieve all KB chunks scoped strictly to one Daily Brew product."""
        start = perf_counter()
        query = normalize_query(question)
        product_map: dict[str, tuple[str, ...]] = {
            "original_cold_brew": ("original_cold_brew", "cold_brew_bottle"),
            "cold_brew_bottle": ("cold_brew_bottle", "original_cold_brew"),
            "homemade_cold_brew": ("homemade_cold_brew",),
            "instant_coffee": ("instant_coffee",),
            "coffee_beans": ("coffee_beans",),
        }
        allowed_products = product_map.get(product_hint)
        if allowed_products is None:
            return self.search(question)

        selected = tuple(c for c in self.chunks if c.product in allowed_products)
        if not selected:
            return self.search(question)

        evidence_text = format_evidence(selected)
        elapsed = (perf_counter() - start) * 1000
        return RetrievalResult(
            status="SUPPORTED",
            chunks=selected,
            missing_details=(),
            retrieval_latency_ms=elapsed,
            context_tokens=_estimate_tokens(evidence_text),
            corrective_retried=False,
            backend=self.backend_name,
            query=query,
        )


@lru_cache(maxsize=4)
def _cached_retriever(kb_resolved: str, meta_resolved: str) -> KnowledgeRetriever:
    return KnowledgeRetriever(Path(kb_resolved), Path(meta_resolved))


def get_retriever(
    kb_path: Path = DEFAULT_KB_PATH,
    metadata_path: Path = DEFAULT_METADATA_PATH,
) -> KnowledgeRetriever:
    return _cached_retriever(str(kb_path.resolve()), str(metadata_path.resolve()))

import json
from pathlib import Path

import pytest

from daily_brew.chatbot.retrieval import (
    KnowledgeRetriever,
    get_retriever,
    load_chunks,
    normalize_query,
    reciprocal_rank_fusion,
)


def _compute_ir_metrics(retriever: KnowledgeRetriever) -> tuple[float, float, float]:
    cases = json.loads(Path("eval/retrieval_expected.json").read_text(encoding="utf-8"))
    assert len(cases) == 25
    recalls: list[float] = []
    precisions: list[float] = []
    reciprocal_ranks: list[float] = []
    for case in cases:
        result = retriever.search(case["question"], top_k=3)
        retrieved = [c.chunk_id for c in result.chunks]
        expected = set(case["expected_chunks"])
        forbidden = set(case["forbidden_chunks"])
        assert result.status == case["expected_status"], case["id"]
        assert not (set(retrieved) & forbidden), f"{case['id']}: leaked {retrieved}"
        if expected:
            hits = len(set(retrieved) & expected)
            recalls.append(hits / len(expected))
            precisions.append(hits / len(retrieved) if retrieved else 0.0)
            rr = 0.0
            for rank, cid in enumerate(retrieved, start=1):
                if cid in expected:
                    rr = 1.0 / rank
                    break
            reciprocal_ranks.append(rr)
        else:
            assert retrieved == []
            recalls.append(1.0)
            precisions.append(1.0)
            reciprocal_ranks.append(1.0)
    return (
        sum(recalls) / len(recalls),
        sum(precisions) / len(precisions),
        sum(reciprocal_ranks) / len(reciprocal_ranks),
    )


def test_load_chunks_validates_parent_traceability(tmp_path):
    kb_copy = tmp_path / "entries.json"
    kb_copy.write_bytes(Path("kb/entries.json").read_bytes())
    meta = json.loads(Path("kb/retrieval_metadata.json").read_text(encoding="utf-8"))
    meta[0]["text"] = "Invented text not in KB-001"
    bad_meta = tmp_path / "retrieval_metadata.json"
    bad_meta.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="not supported"):
        load_chunks(kb_copy, bad_meta)


def test_index_reuse_and_both_backends():
    fts = KnowledgeRetriever(backend="fts5")
    bm25 = KnowledgeRetriever(backend="bm25")
    try:
        assert fts.backend_name == "sqlite_fts5"
        assert bm25.backend_name == "stdlib_bm25"
        assert fts.index_build_ms >= 0 and bm25.index_build_ms >= 0
        assert len(fts.chunks) == len(bm25.chunks) == 19
        assert _compute_ir_metrics(fts) == (1.0, 1.0, 1.0)
        assert _compute_ir_metrics(bm25) == (1.0, 1.0, 1.0)
    finally:
        fts.close()
        bm25.close()
    assert get_retriever() is get_retriever()


def test_query_normalization_preserves_original_and_maps_hinglish():
    norm = normalize_query(
        "Open karne ke baad cold brew fridge mein kitne din chalega?"
    )
    assert "Open karne ke baad" in norm.original
    assert "after opening" in norm.normalized
    assert "refrigerated" in norm.normalized
    assert "how many days" in norm.normalized


def test_rrf_deterministic_ranking():
    fused = reciprocal_rank_fusion([["KB-009a", "KB-010a"], ["KB-010a", "KB-009a"]])
    assert fused[0][0] == "KB-009a" and fused[1][0] == "KB-010a"
    assert fused[0][1] == pytest.approx(fused[1][1])


def test_product_isolation_and_remaining_kb_entries():
    retriever = KnowledgeRetriever()
    try:
        instant_store = retriever.search("How should I store my instant coffee jar?")
        assert [c.chunk_id for c in instant_store.chunks] == ["KB-011a"]

        instant_brew = retriever.search("How do I prepare instant coffee?")
        assert [c.chunk_id for c in instant_brew.chunks] == ["KB-007a"]

        beans_grind = retriever.search("What grind should I use for a French press?")
        assert [c.chunk_id for c in beans_grind.chunks] == ["KB-006a"]

        promo = retriever.search("My promo code failed at checkout")
        assert [c.chunk_id for c in promo.chunks] == ["KB-012a"]

        unknown = retriever.search("Do you sell espresso machines?")
        assert unknown.status == "UNSUPPORTED"
        assert unknown.chunks == ()
        assert unknown.corrective_retried is True
    finally:
        retriever.close()

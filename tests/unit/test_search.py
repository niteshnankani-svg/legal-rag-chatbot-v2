from legal_rag.retrieval.search import Hit, rrf


def hit(chunk_id: str) -> Hit:
    return Hit(chunk_id, chunk_id.rsplit("-", 1)[0], [], "header", "text", 0.0)


def test_rrf_rewards_chunks_found_by_both_lists():
    vector = [hit("BNS-318-1"), hit("BNS-316-1"), hit("BNS-303-1")]
    keyword = [hit("BNS-303-1"), hit("BNS-318-1")]
    fused = rrf([vector, keyword])
    assert [h.chunk_id for h in fused] == ["BNS-318-1", "BNS-303-1", "BNS-316-1"]
    assert fused[0].score == 1 / 61 + 1 / 62


def test_rrf_of_one_list_keeps_its_order():
    hits = [hit("A-1-1"), hit("B-1-1"), hit("C-1-1")]
    assert [h.chunk_id for h in rrf([hits])] == ["A-1-1", "B-1-1", "C-1-1"]

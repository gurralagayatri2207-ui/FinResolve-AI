from app.retrieval import retrieve, embed, documents
import math

def test_policy_first():
    docs,mode=retrieve("transfer pending","P-102")
    assert docs[0]["id"]=="P-102"
    assert mode=="offline_hybrid"
    assert len({d["id"] for d in docs})==len(docs)

def test_vector_norm():
    vector=embed("card card fee")
    assert len(vector)==256
    assert math.isclose(sum(v*v for v in vector),1)
    assert vector==embed("card card fee")

def test_fixture_ids():
    docs=documents()
    assert len(docs)>=10
    assert len({d["id"] for d in docs})==len(docs)

def test_fusion():
    from app.retrieval import fuse
    assert fuse(["a","b"],["b","c"])[0]=="b"

def test_qdrant_embedded(monkeypatch):
    import pytest
    qdrant=pytest.importorskip("qdrant_client")
    from app.retrieval import index
    client=index(qdrant.QdrantClient(":memory:"))
    result,mode=retrieve("duplicate card charge","P-101",client=client)
    assert mode=="qdrant_hybrid"
    assert result[0]["id"]=="P-101"
    assert len(result)==4
    client.close()

import uuid

from app.retrieval.bm25 import Bm25Index


def test_exact_term_ranks_first_and_filter_works():
    ids = [uuid.uuid4() for _ in range(3)]
    index = Bm25Index(ids, ["ATP is made in mitochondria", "Volcanoes erupt lava",
                            "Photosynthesis uses sunlight"])
    assert index.search("mitochondria ATP", top_k=3)[0].chunk_id == ids[0]
    assert index.search("lava", top_k=3, allowed={ids[0]}) == []
    assert index.search("the of", top_k=3) == []   # only stop words
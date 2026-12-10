"""Print one real-text scenario end to end: its causal chain, every memory with its label,
scores and ranks, and the top five under similarity, multiplicative and additive fusion.

The worked example in the SRW paper's appendix is this script's output, so the example is a
benchmark instance and not a hand-written illustration. Uses only cached embeddings.

    python -m tcmfbench.show_example --index 0
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import _bootstrap  # noqa: F401
from . import methods as M
from .embed_client import EmbedClient
from .realtext import RealConfig, generate_realtext
from .run_realtext import ORIGINAL_DOMAINS, THR

SHIPPED_MULT_LAMBDA = 0.6
ADD_LAMBDA = 4.0


def _cos(a, b) -> float:
    import numpy as np
    a, b = np.asarray(a), np.asarray(b)
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--index", type=int, default=0, help="scenario index within seed 0's run")
    p.add_argument("--cache", type=str, default="results_realtext/emb_cache.json")
    args = p.parse_args()

    embedder = EmbedClient(cache_path=Path(args.cache))
    sc = generate_realtext(f"r{args.index:04d}", RealConfig(n_domains=ORIGINAL_DOMAINS),
                           args.index, embedder)
    mat = M.materialize(sc)

    print(f"domain: {sc.domain}")
    print("causal chain (root cause first):")
    for ev in sc.events:
        print(f"  [{ev.kind}] t={ev.tick} {ev.text}")
    print(f"edges: {len(sc.edges)}")

    epi = M._episodic_scores(mat)
    boost = M._causal_boosts(mat, THR)
    rankings = {
        "similarity": M.rank_semantic(mat),
        "mult(0.6)": M.rank_tcmf_multiplicative(mat, lam=SHIPPED_MULT_LAMBDA, threshold=THR),
        "add(4)": M.rank_tcmf_additive(mat, lam=ADD_LAMBDA, threshold=THR),
    }
    rank_of = {name: {mid: r + 1 for r, mid in enumerate(order)} for name, order in rankings.items()}

    print("\nmemories (label | imp | cos to crisis | episodic | causal | rank sim/mult/add):")
    for mid in sorted(mat.all_ids, key=lambda i: rank_of["add(4)"][i]):
        m = mat.mem[mid]
        ranks = "/".join(str(rank_of[n][mid]) for n in rankings)
        print(f"  {m['label']:<13} {m['importance']:>4} {_cos(m['embedding'], sc.query_embedding):6.2f}"
              f" {epi[mid]:6.2f} {boost[mid]:5.2f}  {ranks:<9} {m['text']}")

    for name, order in rankings.items():
        hits = sum(1 for i in order[:5] if i in mat.gold_ids)
        print(f"top5 {name}: {hits}/{len(mat.gold_ids)} gold -> "
              + ", ".join(mat.mem[i]["label"] for i in order[:5]))
    print(f"query: {sc.query_text}")


if __name__ == "__main__":
    main()

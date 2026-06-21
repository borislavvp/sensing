"""Phase 0: unsupervised context labels from video frames.

Pipeline (initial.md §5.1, hardened per IMPROVEMENTS.md §4):
  1. Sample frames at cfg.context.frame_fps from the egocentric video.
  2. Embed each frame with a FROZEN backbone (DINOv2 default, or CLIP).
  3. Cluster embeddings (HDBSCAN default, or k-means) -> a context id per frame.
  4. VALIDATE the clustering (silhouette / Calinski-Harabasz) and reject if it fails
     cfg.context.min_silhouette — because every downstream label depends on it.

Treat clustering as an experiment with its own metrics, not a silent preprocessing step.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import ContextConfig


@dataclass
class ClusterResult:
    labels: object            # (N,) int array; -1 = noise (HDBSCAN)
    n_clusters: int
    silhouette: float
    calinski_harabasz: float
    noise_fraction: float
    passed: bool              # silhouette >= cfg.min_silhouette

    def summary(self) -> str:
        return (f"clusters={self.n_clusters} silhouette={self.silhouette:.3f} "
                f"CH={self.calinski_harabasz:.0f} noise={self.noise_fraction:.1%} "
                f"passed={self.passed}")


def cluster_embeddings(embeddings, cfg: ContextConfig) -> ClusterResult:
    """Cluster frame embeddings and validate. ``embeddings`` is (N, D) float array."""
    import numpy as np
    from sklearn.metrics import calinski_harabasz_score, silhouette_score

    X = np.asarray(embeddings, dtype="float64")

    if cfg.cluster_algo == "hdbscan":
        import hdbscan

        clusterer = hdbscan.HDBSCAN(min_cluster_size=cfg.hdbscan_min_cluster_size)
        labels = clusterer.fit_predict(X)
    elif cfg.cluster_algo == "kmeans":
        from sklearn.cluster import KMeans

        labels = KMeans(n_clusters=cfg.n_clusters, n_init="auto").fit_predict(X)
    else:
        raise ValueError(f"Unknown cluster_algo: {cfg.cluster_algo!r}")

    mask = labels >= 0  # exclude noise from quality metrics
    uniq = sorted(set(labels[mask].tolist()))
    noise_frac = float((~mask).mean())

    if len(uniq) >= 2 and mask.sum() > len(uniq):
        sil = float(silhouette_score(X[mask], labels[mask]))
        ch = float(calinski_harabasz_score(X[mask], labels[mask]))
    else:
        sil, ch = -1.0, 0.0

    return ClusterResult(
        labels=labels,
        n_clusters=len(uniq),
        silhouette=sil,
        calinski_harabasz=ch,
        noise_fraction=noise_frac,
        passed=sil >= cfg.min_silhouette,
    )


def select_k(embeddings, k_values, cfg: ContextConfig) -> dict[int, ClusterResult]:
    """Sweep candidate K (k-means) and return per-K results — answers "how many K?".

    Addresses the §11 open question / IMPROVEMENTS.md §4: pin K by stability/quality
    rather than guessing.
    """
    out: dict[int, ClusterResult] = {}
    for k in k_values:
        sub = ContextConfig(**{**cfg.__dict__, "cluster_algo": "kmeans", "n_clusters": k})
        out[k] = cluster_embeddings(embeddings, sub)
    return out


def _cli(argv: list[str] | None = None) -> int:
    """`as-cluster <embeddings.npy> [config.yaml]` — cluster + print validation."""
    import argparse

    import numpy as np

    from ..config import Config

    ap = argparse.ArgumentParser(description="Cluster frame embeddings into contexts.")
    ap.add_argument("embeddings_npy")
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)
    emb = np.load(args.embeddings_npy)
    res = cluster_embeddings(emb, cfg.context)
    print(res.summary())
    return 0 if res.passed else 1

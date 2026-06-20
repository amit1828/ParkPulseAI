# """
# Hotspot Detection using HDBSCAN (Hierarchical DBSCAN).

# Why HDBSCAN over DBSCAN:
# - Handles variable-density clusters (city centre vs suburbs)
# - No epsilon parameter to tune — adapts automatically
# - Provides cluster membership probability scores
# - Better at finding clusters of varying shapes and sizes
# - Proven superior for urban spatial clustering tasks
# """
# import numpy as np
# import pandas as pd
# import logging

# log = logging.getLogger(__name__)
# EARTH_RADIUS_M = 6_371_000

# def detect_hotspots(
#     df: pd.DataFrame,
#     min_cluster_size: int = 15,
#     min_samples: int = 5,
#     cluster_selection_epsilon: float = 0.0,
# ) -> pd.DataFrame:
#     """
#     Cluster geo points with HDBSCAN using haversine distance.

#     Parameters
#     ----------
#     min_cluster_size : int
#         Minimum points to form a cluster (analogous to DBSCAN min_samples).
#         Higher = fewer, bigger clusters. For 298k points, 15 works well.
#     min_samples : int
#         Controls how conservative clustering is. Higher = noisier outliers.
#     cluster_selection_epsilon : float
#         Merge clusters closer than this (in radians). 0 = pure HDBSCAN.
#     """
#     try:
#         import hdbscan
#     except ImportError:
#         raise ImportError("Run: pip install hdbscan")

#     coords_rad = np.radians(df[['latitude', 'longitude']].values)

#     clusterer = hdbscan.HDBSCAN(
#         min_cluster_size=min_cluster_size,
#         min_samples=min_samples,
#         metric='haversine',
#         cluster_selection_epsilon=cluster_selection_epsilon,
#         cluster_selection_method='eom',   # Excess of Mass — best for spatial data
#         prediction_data=True,
#     )

#     df = df.copy()
#     df['cluster_id']          = clusterer.fit_predict(coords_rad)
#     df['cluster_probability'] = clusterer.probabilities_    # 0–1 membership confidence

#     n_clusters = len(set(df['cluster_id'])) - (1 if -1 in df['cluster_id'].values else 0)
#     noise      = (df['cluster_id'] == -1).sum()
#     assigned   = (df['cluster_id'] >= 0).sum()

#     log.info(f"[HDBSCAN] {n_clusters} clusters · {assigned:,} assigned · {noise:,} noise")
#     return df


"""
Hotspot Detection using HDBSCAN (Hierarchical DBSCAN).

Why HDBSCAN over DBSCAN:
- Handles variable-density clusters (city centre vs suburbs)
- No epsilon parameter to tune — adapts automatically
- Provides cluster membership probability scores
- Better at finding clusters of varying shapes and sizes
- Proven superior for urban spatial clustering tasks
"""
import numpy as np
import pandas as pd
import logging

log = logging.getLogger(__name__)
EARTH_RADIUS_M = 6_371_000

def detect_hotspots(
    df: pd.DataFrame,
    min_cluster_size: int = 120,
    min_samples: int = 10,
    cluster_selection_epsilon: float = 0.0,
) -> pd.DataFrame:
    """
    Cluster geo points with HDBSCAN using haversine distance.

    Parameters
    ----------
    min_cluster_size : int
        Minimum points to form a cluster.
        Rule of thumb: dataset_size / 2000.
        For 298k points → 120–150 gives 30–80 meaningful city-scale clusters.
        Too small (e.g. 15) produces thousands of micro-clusters that are hard
        to act on and inflate CRITICAL/HIGH counts.
    min_samples : int
        Controls noise sensitivity. Higher = more noise points flagged.
    cluster_selection_epsilon : float
        Merge clusters closer than this (in radians). 0 = pure HDBSCAN.
    """
    try:
        import hdbscan
    except ImportError:
        raise ImportError("Run: pip install hdbscan")

    coords_rad = np.radians(df[['latitude', 'longitude']].values)

    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=min_cluster_size,
        min_samples=min_samples,
        metric='haversine',
        cluster_selection_epsilon=cluster_selection_epsilon,
        cluster_selection_method='eom',   # Excess of Mass — best for spatial data
        prediction_data=True,
    )

    df = df.copy()
    df['cluster_id']          = clusterer.fit_predict(coords_rad)
    df['cluster_probability'] = clusterer.probabilities_    # 0–1 membership confidence

    n_clusters = len(set(df['cluster_id'])) - (1 if -1 in df['cluster_id'].values else 0)
    noise      = (df['cluster_id'] == -1).sum()
    assigned   = (df['cluster_id'] >= 0).sum()

    log.info(f"[HDBSCAN] {n_clusters} clusters · {assigned:,} assigned · {noise:,} noise")
    return df
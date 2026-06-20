"""
Congestion Risk Index (CRI) Calculator.
CRI = weighted combination of cluster density, junction proximity,
multi-violation rate, and temporal peak factors.
"""
import pandas as pd
import numpy as np

WEIGHTS = {
    'count':               0.40,
    'violation_diversity': 0.15,
    'junction_proximity':  0.25,
    'multi_violation_avg': 0.20,
}

def compute_cri(cluster_stats: pd.DataFrame) -> pd.DataFrame:
    cs = cluster_stats.copy()
    # Normalize each dimension to [0,1]
    for col in ['count', 'violation_diversity', 'num_violations_avg']:
        rng = cs[col].max() - cs[col].min()
        cs[col + '_norm'] = (cs[col] - cs[col].min()) / (rng if rng else 1)

    cs['raw_cri'] = (
        WEIGHTS['count']               * cs['count_norm'] +
        WEIGHTS['violation_diversity'] * cs['violation_diversity_norm'] +
        WEIGHTS['junction_proximity']  * cs['junction'] +
        WEIGHTS['multi_violation_avg'] * cs['num_violations_avg_norm']
    )
    cs['cri_score']  = (cs['raw_cri'] / cs['raw_cri'].max() * 100).round(1)
    cs['risk_level'] = pd.cut(cs['cri_score'],
        bins=[0, 25, 50, 75, 100],
        labels=['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'])
    return cs.sort_values('cri_score', ascending=False).reset_index(drop=True)

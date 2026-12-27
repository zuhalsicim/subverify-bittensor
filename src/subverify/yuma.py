"""Exact Bittensor u16 Weight-Quantization Verifier & Yuma Consensus Adversarial Simulator.

Implements:
- Exact Bittensor `u16` weight quantization (`0..65535`, max-normalized) + rank-inversion / underflow audit (BT001)
- Exact Yuma Consensus epoch step (kappa clipping, ranks, trust, incentives, EMA/liquid-alpha bonds, dividends)
- Weight-Copying Collusion Detector (BT002: pairwise cosine similarity & JS divergence across validators)
- Sybil Split-Gain Resistance Audit (BT003)
- Validator Cartel Stress Test across 20% / 33% / 49% adversarial stake shares (BT004)
"""
from __future__ import annotations

import math
from typing import Any

U16_MAX = 65535


def quantize_weights_u16(
    weights: list[float],
    *,
    min_allowed_weights: int = 1,
    max_weights_limit: int = U16_MAX,
) -> dict[str, Any]:
    """Audit float64 validator weights against Bittensor's exact u16 quantization & limits (BT001)."""
    n = len(weights)
    issues: list[dict[str, Any]] = []
    if n == 0:
        return {"ok": False, "u16": [], "issues": [{"rule": "BT001", "severity": "error", "msg": "Empty weight vector"}]}

    bad_idx = [i for i, w in enumerate(weights) if not math.isfinite(w) or w < 0.0]
    if bad_idx:
        issues.append({"rule": "BT004", "severity": "error", "msg": f"Non-finite or negative weights at UIDs {bad_idx[:8]}"})
        return {"ok": False, "u16": [], "issues": issues}

    total = sum(weights)
    if total <= 0.0:
        issues.append({"rule": "BT004", "severity": "error", "msg": "All-zero weight vector rejected by subtensor set_weights"})
        return {"ok": False, "u16": [0] * n, "issues": issues}

    max_w = max(weights)
    # Bittensor convert_weights_and_uids_for_emit normalizes by max weight into [0, U16_MAX]
    # and clamps each entry to max_weights_limit when set_weights applies row normalization.
    norm_sum = [w / total for w in weights]
    u16_vals = [min(max_weights_limit, int(round((w / max_w) * U16_MAX))) for w in weights]

    nonzero_fp = [i for i, w in enumerate(weights) if w > 0.0]
    underflowed = [i for i in nonzero_fp if u16_vals[i] == 0]
    if underflowed:
        issues.append({
            "rule": "BT001",
            "severity": "warning",
            "msg": f"{len(underflowed)} nonzero float64 miner weight(s) collapsed to 0 under u16 quantization (UIDs {underflowed[:8]})",
        })

    if len([v for v in u16_vals if v > 0]) < min_allowed_weights:
        issues.append({
            "rule": "BT001",
            "severity": "error",
            "msg": f"Active nonzero weights ({len([v for v in u16_vals if v > 0])}) below subnet min_allowed_weights ({min_allowed_weights})",
        })

    # Detect ordinal rank ties / inversions introduced by u16 quantization
    concordant = 0
    discordant_or_collapsed = 0
    for i in range(n):
        for j in range(i + 1, n):
            if abs(weights[i] - weights[j]) > 1e-12:
                fp_sign = 1 if weights[i] > weights[j] else -1
                q_diff = u16_vals[i] - u16_vals[j]
                if q_diff * fp_sign > 0:
                    concordant += 1
                else:
                    discordant_or_collapsed += 1
    total_pairs = concordant + discordant_or_collapsed
    rank_preservation = 1.0 if total_pairs == 0 else concordant / total_pairs
    if discordant_or_collapsed > 0:
        issues.append({
            "rule": "BT001",
            "severity": "warning",
            "msg": f"u16 quantization collapsed or inverted {discordant_or_collapsed}/{total_pairs} ordered miner pairs (rank preservation={rank_preservation:.4f})",
        })

    # L1 drift after dequantizing back to simplex
    q_sum = sum(u16_vals) or 1
    dequant = [v / q_sum for v in u16_vals]
    l1_drift = sum(abs(a - b) for a, b in zip(norm_sum, dequant))

    return {
        "ok": not any(it["severity"] == "error" for it in issues),
        "u16": u16_vals,
        "nonzero_fp": len(nonzero_fp),
        "nonzero_u16": len([v for v in u16_vals if v > 0]),
        "underflowed_uids": underflowed,
        "rank_preservation": round(rank_preservation, 6),
        "l1_simplex_drift": round(l1_drift, 6),
        "issues": issues,
    }


def _row_normalize(mat: list[list[float]]) -> list[list[float]]:
    out = []
    for row in mat:
        s = sum(max(0.0, x) for x in row)
        out.append([max(0.0, x) / s if s > 0 else 0.0 for x in row])
    return out


def yuma_consensus_step(
    stakes: list[float],
    weight_matrix: list[list[float]],
    *,
    kappa: float = 0.5,
    prev_bonds: list[list[float]] | None = None,
    alpha_low: float = 0.7,
    alpha_high: float = 0.9,
    liquid_alpha: bool = True,
    bond_penalty: float = 0.0,
) -> dict[str, Any]:
    """Run one exact Bittensor Yuma Consensus epoch across V validators and M miners."""
    v_cnt = len(stakes)
    m_cnt = len(weight_matrix[0]) if v_cnt > 0 else 0
    s_tot = sum(max(0.0, s) for s in stakes) or 1.0
    S = [max(0.0, s) / s_tot for s in stakes]
    W = _row_normalize(weight_matrix)

    # 1. Stake-weighted consensus clipping threshold C_j = highest w where sum_{i: W_ij >= w} S_i >= kappa
    C = [0.0] * m_cnt
    for j in range(m_cnt):
        pairs = sorted(((W[i][j], S[i]) for i in range(v_cnt)), key=lambda p: -p[0])
        acc = 0.0
        for w_val, st in pairs:
            acc += st
            if acc >= kappa:
                C[j] = w_val
                break

    # 2. Clipped weights W_bar[i][j] = min(W[i][j], C[j])
    W_bar = [[min(W[i][j], C[j]) for j in range(m_cnt)] for i in range(v_cnt)]

    # 3. Pre-ranks, Ranks, Trust, and Normalized Incentives
    R_pre = [sum(S[i] * W[i][j] for i in range(v_cnt)) for j in range(m_cnt)]
    R = [sum(S[i] * W_bar[i][j] for i in range(v_cnt)) for j in range(m_cnt)]
    T = [R[j] / R_pre[j] if R_pre[j] > 1e-12 else 0.0 for j in range(m_cnt)]
    r_sum = sum(R) or 1.0
    I = [r / r_sum for r in R]

    # 4. Instantaneous bonds Delta_B[i][j] normalized per miner column j (with optional bond penalty for over-clipping)
    W_bond = [
        [max(0.0, W_bar[i][j] - bond_penalty * max(0.0, W[i][j] - C[j])) for j in range(m_cnt)]
        for i in range(v_cnt)
    ]
    dB = [[0.0] * m_cnt for _ in range(v_cnt)]
    for j in range(m_cnt):
        col = [S[i] * W_bond[i][j] for i in range(v_cnt)]
        cs = sum(col)
        if cs > 1e-12:
            for i in range(v_cnt):
                dB[i][j] = col[i] / cs

    # 5. EMA Bonds B[i][j] (supports liquid alpha depending on consensus C[j])
    if prev_bonds is None:
        B = [row[:] for row in dB]
    else:
        B = [[0.0] * m_cnt for _ in range(v_cnt)]
        for j in range(m_cnt):
            a_j = (alpha_low + (alpha_high - alpha_low) * min(1.0, C[j] * m_cnt)) if liquid_alpha else alpha_low
            for i in range(v_cnt):
                B[i][j] = a_j * dB[i][j] + (1.0 - a_j) * prev_bonds[i][j]

    # 6. Validator Dividends D_i = sum_j B[i][j] * I[j], normalized
    D_raw = [sum(B[i][j] * I[j] for j in range(m_cnt)) for i in range(v_cnt)]
    d_sum = sum(D_raw) or 1.0
    D = [d / d_sum for d in D_raw]

    return {
        "stakes_norm": [round(x, 6) for x in S],
        "consensus": [round(x, 6) for x in C],
        "trust": [round(x, 6) for x in T],
        "incentives": [round(x, 6) for x in I],
        "dividends": [round(x, 6) for x in D],
        "bonds": B,
    }


def detect_weight_copying(weight_matrix: list[list[float]], *, cosine_threshold: float = 0.995) -> dict[str, Any]:
    """Detect validator weight-copying collusion via pairwise cosine similarity & JS divergence (BT002)."""
    W = _row_normalize(weight_matrix)
    v_cnt = len(W)
    suspect_pairs = []
    max_cos = 0.0

    for i in range(v_cnt):
        for k in range(i + 1, v_cnt):
            dot = sum(a * b for a, b in zip(W[i], W[k]))
            ni = math.sqrt(sum(a * a for a in W[i]))
            nk = math.sqrt(sum(b * b for b in W[k]))
            cos = dot / (ni * nk) if ni > 0 and nk > 0 else 0.0
            # Jensen-Shannon divergence (base 2, in [0, 1])
            js = 0.0
            for a, b in zip(W[i], W[k]):
                m = 0.5 * (a + b)
                if a > 1e-12 and m > 1e-12:
                    js += 0.5 * a * math.log2(a / m)
                if b > 1e-12 and m > 1e-12:
                    js += 0.5 * b * math.log2(b / m)
            max_cos = max(max_cos, cos)
            if cos >= cosine_threshold:
                suspect_pairs.append({
                    "validator_a": i,
                    "validator_b": k,
                    "cosine_similarity": round(cos, 6),
                    "js_divergence": round(js, 6),
                })

    return {
        "validators_checked": v_cnt,
        "cosine_threshold": cosine_threshold,
        "max_pairwise_cosine": round(max_cos, 6),
        "suspect_pairs": suspect_pairs,
        "collusion_detected": len(suspect_pairs) > 0,
    }


def run_adversarial_yuma_suite(kappa: float = 0.5) -> dict[str, Any]:
    """Run deterministic adversarial stress tests against Yuma Consensus (Cartel + Sybil + Weight-Copying)."""
    # 1. Cartel attack across 20%, 33%, 49% stake shares trying to boost bad miner UID 4
    cartel_results = []
    honest_base = [0.40, 0.30, 0.20, 0.10, 0.00]
    cartel_vec = [0.00, 0.00, 0.00, 0.00, 1.00]
    for cartel_share in (0.20, 0.33, 0.49):
        honest_each = (1.0 - cartel_share) / 4.0
        stakes = [honest_each] * 4 + [cartel_share]
        W = [honest_base] * 4 + [cartel_vec]
        out = yuma_consensus_step(stakes, W, kappa=kappa)
        leaked_to_bad_miner = out["incentives"][4]
        cartel_results.append({
            "cartel_stake_share": cartel_share,
            "bad_miner_incentive": leaked_to_bad_miner,
            "cartel_dividend_share": out["dividends"][4],
            "resisted": leaked_to_bad_miner == 0.0,
        })

    # 2. Sybil split-gain check: splitting Miner 0 (score 0.40) into 2 identical Sybil UIDs
    stakes_s = [0.25, 0.25, 0.25, 0.25]
    W_orig = [[0.40, 0.30, 0.20, 0.10]] * 4
    out_orig = yuma_consensus_step(stakes_s, W_orig, kappa=kappa)
    # Under honest proportional scoring, splitting a miner splits its score 0.20 + 0.20 -> zero Sybil gain
    W_split_honest = [[0.20, 0.20, 0.30, 0.20, 0.10]] * 4
    out_split = yuma_consensus_step(stakes_s, W_split_honest, kappa=kappa)
    sybil_gain = round((out_split["incentives"][0] + out_split["incentives"][1]) - out_orig["incentives"][0], 6)

    # 3. Weight-copying detection demonstration (V0, V1, V2 independent; V3 exact copy of V0)
    W_copy = [
        [0.42, 0.28, 0.18, 0.12],
        [0.36, 0.31, 0.21, 0.12],
        [0.45, 0.22, 0.19, 0.14],
        [0.42, 0.28, 0.18, 0.12],  # exact weight-copying validator!
    ]
    copy_audit = detect_weight_copying(W_copy)

    # 4. u16 weight quantization underflow & rank-inversion stress test
    quant_clean = quantize_weights_u16([0.50, 0.30, 0.15, 0.05], min_allowed_weights=4)
    quant_underflow = quantize_weights_u16([0.9999, 5e-5, 4e-5, 1e-5, 1e-6], min_allowed_weights=4)

    return {
        "kappa": kappa,
        "cartel_stress": cartel_results,
        "cartel_all_resisted": all(r["resisted"] for r in cartel_results),
        "sybil_split_gain": sybil_gain,
        "sybil_resistant": abs(sybil_gain) <= 1e-5,
        "weight_copying_demo": copy_audit,
        "u16_quantization_clean": quant_clean,
        "u16_quantization_underflow_probe": quant_underflow,
    }

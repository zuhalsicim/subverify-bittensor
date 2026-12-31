"""Live Metagraph Health Metrics (Nakamoto, Gini, HHI) & Exact Paired Statistical Release Gate."""
from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any


def nakamoto_coefficient(values: list[float], threshold: float = 0.50) -> int:
    pos = sorted((v for v in values if v > 0), reverse=True)
    tot = sum(pos)
    if tot <= 0:
        return 0
    acc = 0.0
    for idx, v in enumerate(pos, start=1):
        acc += v
        if acc / tot >= threshold:
            return idx
    return len(pos)


def gini_coefficient(values: list[float]) -> float:
    pos = sorted(v for v in values if v > 0)
    n = len(pos)
    if n <= 1:
        return 0.0
    tot = sum(pos)
    if tot <= 0:
        return 0.0
    num = sum((2 * (i + 1) - n - 1) * x for i, x in enumerate(pos))
    return round(num / (n * tot), 4)


def hhi_index(values: list[float]) -> float:
    pos = [v for v in values if v > 0]
    tot = sum(pos)
    if tot <= 0:
        return 0.0
    return round(sum((v / tot) ** 2 for v in pos), 4)


def audit_live_metagraph(meta: dict[str, Any]) -> dict[str, Any]:
    """Audit a live decoded Bittensor Finney/Testnet SelectiveMetagraph for concentration, health & hyperparameters."""
    num_uids = int(meta.get("num_uids") or len(meta.get("active") or []))
    active = meta.get("active") or []
    vperm = meta.get("validator_permit") or []
    stakes = meta.get("total_stake_tao") or []
    incentives = meta.get("incentives_norm") or []
    dividends = meta.get("dividends_norm") or []
    emissions = meta.get("emission_tao") or []

    val_stakes = [stakes[i] for i in range(min(len(stakes), len(vperm))) if vperm[i]]
    miner_inc = [incentives[i] for i in range(min(len(incentives), len(vperm))) if not vperm[i]]
    active_count = sum(1 for a in active if a)
    val_count = sum(1 for v in vperm if v)
    zero_emission_uids = sum(1 for e in emissions if e <= 0.0)

    nakamoto_50 = nakamoto_coefficient(val_stakes, 0.50)
    nakamoto_33 = nakamoto_coefficient(val_stakes, 0.3333)
    stake_gini = gini_coefficient(val_stakes)
    stake_hhi = hhi_index(val_stakes)
    incentive_gini = gini_coefficient(miner_inc)

    findings: list[dict[str, Any]] = []
    if not meta.get("commit_reveal_weights_enabled"):
        findings.append({
            "ruleId": "BT002",
            "level": "warning",
            "message": f"SN{meta['netuid']} has commit_reveal_weights_enabled=False — validators remain exposed to real-time weight copying.",
        })
    if nakamoto_50 <= 3 and val_count >= 5:
        findings.append({
            "ruleId": "BT004",
            "level": "warning",
            "message": f"SN{meta['netuid']} validator stake Nakamoto-50 coefficient is {nakamoto_50} (top {nakamoto_50} validators hold >=50% stake; Gini={stake_gini}).",
        })
    if num_uids > 0 and (zero_emission_uids / num_uids) > 0.35:
        findings.append({
            "ruleId": "BT005",
            "level": "note",
            "message": f"SN{meta['netuid']} has {zero_emission_uids}/{num_uids} ({100*zero_emission_uids/num_uids:.1f}%) UIDs receiving zero emission.",
        })

    ident = meta.get("identity") or {}
    return {
        "netuid": meta["netuid"],
        "network": meta["network"],
        "subnet_name": (ident.get("subnet_name") if isinstance(ident, dict) else None) or meta.get("name") or f"SN{meta['netuid']}",
        "github_repo": ident.get("github_repo") if isinstance(ident, dict) else None,
        "block": meta.get("block"),
        "tempo": meta.get("tempo"),
        "kappa": meta.get("kappa_norm"),
        "min_allowed_weights": meta.get("min_allowed_weights"),
        "max_weights_limit": meta.get("max_weights_limit"),
        "commit_reveal_weights_enabled": bool(meta.get("commit_reveal_weights_enabled")),
        "liquid_alpha_enabled": bool(meta.get("liquid_alpha_enabled")),
        "num_uids": num_uids,
        "max_uids": meta.get("max_uids"),
        "active_uids": active_count,
        "validator_permits": val_count,
        "total_validator_stake_tao": round(sum(val_stakes), 2),
        "nakamoto_50": nakamoto_50,
        "nakamoto_33": nakamoto_33,
        "validator_stake_gini": stake_gini,
        "validator_stake_hhi": stake_hhi,
        "miner_incentive_gini": incentive_gini,
        "zero_emission_uids": zero_emission_uids,
        "total_epoch_emission_tao": round(sum(emissions), 6),
        "findings": findings,
    }


def _binom_two_sided_pvalue(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    m = min(k, n - k)
    # Integer arithmetic avoids coefficient overflow and premature underflow.
    # Conversion to float occurs only for the final probability.
    coefficient = 1
    numerator = 1
    for i in range(1, m + 1):
        coefficient = coefficient * (n - i + 1) // i
        numerator += coefficient
    denominator = 1 << n
    return min(1.0, (2 * numerator) / denominator)


def paired_validator_release_gate(
    baseline_pass: list[bool],
    candidate_pass: list[bool],
    *,
    alpha: float = 0.05,
    min_delta: float = 0.02,
) -> dict[str, Any]:
    """Exact McNemar/binomial sign p-value plus a approximate simultaneous Wilson component interval.
    Decisions are screening aids, not guarantees, and assume independent paired tasks.
    We build a difference interval from two marginal Wilson intervals at Bonferroni
    levels. It is conservative by construction relative to the marginal intervals,
    but Wilson marginal coverage is approximate rather than exact. The exact test
    also protects against calling significance solely from an asymptotic interval.
    """
    if len(baseline_pass) != len(candidate_pass) or len(baseline_pass) == 0:
        raise ValueError("baseline_pass and candidate_pass must be equal-length non-empty boolean sequences")
    if any(type(x) is not bool for x in baseline_pass + candidate_pass):
        raise ValueError("Both inputs must contain booleans only")
    if not math.isfinite(alpha) or not 1e-12 <= alpha < 1:
        raise ValueError("alpha must be finite and in [1e-12, 1)")
    if not math.isfinite(min_delta) or not 0 <= min_delta <= 1:
        raise ValueError("min_delta must be finite and in [0, 1]")
    n = len(baseline_pass)
    n10 = sum(1 for b, c in zip(baseline_pass, candidate_pass) if (not b) and c)  # candidate wins
    n01 = sum(1 for b, c in zip(baseline_pass, candidate_pass) if b and (not c))  # baseline wins
    n11 = sum(1 for b, c in zip(baseline_pass, candidate_pass) if b and c)
    n00 = n - n10 - n01 - n11

    disc = n10 + n01
    delta = (n10 - n01) / n
    p_val = _binom_two_sided_pvalue(n10, disc)

    # Simultaneous marginal Wilson components for the two discordant outcomes.
    # A Bonferroni allocation uses two marginal (1-alpha/2) intervals. The
    # difference bounds allow dependence, without assuming independent p+ and p-.
    # Wilson coverage remains approximate. Nondegenerate for all-zero/all-one.
    z = NormalDist().inv_cdf(1 - alpha / 4)
    def wilson(count: int) -> tuple[float, float]:
        phat = count / n
        den = 1 + z*z/n
        center = (phat + z*z/(2*n)) / den
        half = z * math.sqrt(phat*(1-phat)/n + z*z/(4*n*n)) / den
        return max(0.0, center-half), min(1.0, center+half)
    win_lo, win_hi = wilson(n10)
    loss_lo, loss_hi = wilson(n01)
    ci_low = max(-1.0, win_lo-loss_hi)
    ci_high = min(1.0, win_hi-loss_lo)

    if p_val < alpha and delta >= min_delta and ci_low > 0:
        decision = "SHIP"
    elif p_val < alpha and delta < 0:
        decision = "HOLD"
    else:
        decision = "INCONCLUSIVE"

    return {
        "decision": decision,
        "n_tasks": n,
        "baseline_rate": round((n11 + n01) / n, 4),
        "candidate_rate": round((n11 + n10) / n, 4),
        "candidate_wins_n10": n10,
        "baseline_wins_n01": n01,
        "discordant_pairs": disc,
        "delta": round(delta, 4),
        "exact_sign_pvalue": round(p_val, 6),
        "confidence_interval": [round(ci_low, 4), round(ci_high, 4)],
        "confidence_level": 1 - alpha,
        "ci_method": "paired_wilson_bonferroni_approximate",
        # Preserve the legacy field for callers requesting the 95% level.
        "ci_95": [round(ci_low, 4), round(ci_high, 4)] if abs(alpha - 0.05) < 1e-12 else None,
        "alpha": alpha,
        "min_delta": min_delta,
    }

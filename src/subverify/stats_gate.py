"""Live Metagraph Health Metrics (Nakamoto, Gini, HHI) & Exact Paired Statistical Release Gate."""
from __future__ import annotations

import math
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
    tail = sum(math.comb(n, i) * (0.5 ** n) for i in range(0, m + 1))
    return min(1.0, 2.0 * tail)


def paired_validator_release_gate(
    baseline_pass: list[bool],
    candidate_pass: list[bool],
    *,
    alpha: float = 0.05,
    min_delta: float = 0.02,
) -> dict[str, Any]:
    """Exact paired release gate (exact McNemar/binomial sign test + Tango score CI)
    for deciding whether a candidate validator reward/scoring upgrade should SHIP, HOLD, or INCONCLUSIVE.
    """
    if len(baseline_pass) != len(candidate_pass) or len(baseline_pass) == 0:
        raise ValueError("baseline_pass and candidate_pass must be equal-length non-empty boolean sequences")
    n = len(baseline_pass)
    n10 = sum(1 for b, c in zip(baseline_pass, candidate_pass) if (not b) and c)  # candidate wins
    n01 = sum(1 for b, c in zip(baseline_pass, candidate_pass) if b and (not c))  # baseline wins
    n11 = sum(1 for b, c in zip(baseline_pass, candidate_pass) if b and c)
    n00 = n - n10 - n01 - n11

    disc = n10 + n01
    delta = (n10 - n01) / n
    p_val = _binom_two_sided_pvalue(n10, disc)

    # Newcombe/Tango paired score-style normal interval on delta = (n10 - n01) / n
    z = 1.959964 if abs(alpha - 0.05) < 1e-6 else 1.959964
    var_hat = max(0.0, (n10 + n01) / (n * n) - (delta * delta) / n)
    se = math.sqrt(var_hat) if var_hat > 0 else 0.0
    ci_low = max(-1.0, delta - z * se)
    ci_high = min(1.0, delta + z * se)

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
        "ci_95": [round(ci_low, 4), round(ci_high, 4)],
        "alpha": alpha,
        "min_delta": min_delta,
    }

"""SubVerify Unified CLI:
  python -m subverify.cli snapshot [--subnets 1,18,64]   Fetch live Finney & Testnet audit snapshot + SARIF 2.1.0
  python -m subverify.cli audit --netuid 1               Audit a single live Bittensor subnet
  python -m subverify.cli adversarial                    Run Yuma Consensus adversarial stress suite
  python -m subverify.cli mcp                            Start 6-tool stdio MCP server for Bittensor agents
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from .sarif_mcp import build_sarif, run_mcp_stdio
from .scale_rpc import fetch_chain_status, fetch_live_subnet_metagraph
from .stats_gate import audit_live_metagraph, paired_validator_release_gate
from .yuma import run_adversarial_yuma_suite


def run_live_snapshot(netuids: list[int], out_dir: Path) -> dict:
    finney = fetch_chain_status("finney")
    testnet = fetch_chain_status("testnet")
    audits = []
    for uid in netuids:
        meta = fetch_live_subnet_metagraph(uid, "finney")
        audits.append(audit_live_metagraph(meta))
    adv = run_adversarial_yuma_suite(kappa=0.5)
    # Example paired validator upgrade gate: 60 tasks, candidate wins 14 vs baseline 2 (p=0.0042 -> SHIP)
    gate_ship = paired_validator_release_gate(
        [True] * 38 + [False] * 14 + [True] * 2 + [False] * 6,
        [True] * 38 + [True] * 14 + [False] * 2 + [False] * 6,
    )
    gate_noisy = paired_validator_release_gate(
        [True] * 12 + [False] * 4 + [True] * 2 + [False] * 2,
        [True] * 12 + [True] * 4 + [False] * 2 + [False] * 2,
    )
    snap = {
        "schema": "subverify-bittensor-snapshot/v1",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "finney": finney,
        "testnet": testnet,
        "subnet_audits": audits,
        "adversarial_yuma": adv,
        "release_gate_examples": {"ship_upgrade": gate_ship, "underpowered_inconclusive": gate_noisy},
    }
    sarif = build_sarif(audits, adv)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "live-finney-audit.json").write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    (out_dir / "subverify-audit.sarif").write_text(json.dumps(sarif, indent=2) + "\n", encoding="utf-8")
    return snap


def main() -> None:
    p = argparse.ArgumentParser(prog="subverify", description="SubVerify — Bittensor Subnet Auditor & Yuma Verifier")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_snap = sub.add_parser("snapshot", help="Capture live Finney Mainnet + Testnet audit & SARIF 2.1.0")
    s_snap.add_argument("--subnets", default="1,18,64", help="Comma-separated Finney netuids")
    s_snap.add_argument("--out", default="artifacts", help="Output directory")

    s_aud = sub.add_parser("audit", help="Audit a live Bittensor subnet")
    s_aud.add_argument("--netuid", type=int, default=1)
    s_aud.add_argument("--network", default="finney", choices=["finney", "testnet"])

    sub.add_parser("adversarial", help="Run Yuma Consensus adversarial stress tests")
    sub.add_parser("mcp", help="Start stdio MCP server")

    args = p.parse_args()
    if args.cmd == "snapshot":
        uids = [int(x.strip()) for x in args.subnets.split(",") if x.strip()]
        snap = run_live_snapshot(uids, Path(args.out))
        print(f"Finney Mainnet: block #{snap['finney']['block_number']:,} | {snap['finney']['total_active_subnets']} subnets | lock cost {snap['finney']['subnet_lock_cost_tao']} TAO")
        print(f"Finney Testnet: block #{snap['testnet']['block_number']:,} | spec v{snap['testnet']['spec_version']}")
        for a in snap["subnet_audits"]:
            print(
                f"  SN{a['netuid']:2d} ({a['subnet_name']:8s}): uids={a['num_uids']} vals={a['validator_permits']} "
                f"stake={a['total_validator_stake_tao']:,.0f} TAO | Nakamoto50={a['nakamoto_50']} Gini={a['validator_stake_gini']} "
                f"CR={a['commit_reveal_weights_enabled']} LiquidAlpha={a['liquid_alpha_enabled']}"
            )
        print(f"Yuma Cartel Resisted (20/33/49%): {snap['adversarial_yuma']['cartel_all_resisted']} | Sybil Gain: {snap['adversarial_yuma']['sybil_split_gain']}")
        print(f"Release Gate Demo: ship={snap['release_gate_examples']['ship_upgrade']['decision']} (p={snap['release_gate_examples']['ship_upgrade']['exact_sign_pvalue']}) | noisy={snap['release_gate_examples']['underpowered_inconclusive']['decision']}")
    elif args.cmd == "audit":
        meta = fetch_live_subnet_metagraph(args.netuid, args.network)
        print(json.dumps(audit_live_metagraph(meta), indent=2))
    elif args.cmd == "adversarial":
        print(json.dumps(run_adversarial_yuma_suite(), indent=2))
    elif args.cmd == "mcp":
        run_mcp_stdio()


if __name__ == "__main__":
    main()

# SUBVERIFY — Zero-Dependency Bittensor Metagraph Auditor, Yuma Consensus Adversarial Lab & Release Gate

> **Built for the 2026 Bittensor Global Hackathon — Developer Tools & Infrastructure Track**
>
> **Live Interactive Web Observatory:** https://zuhalsicimkaradavut.com/subverify-bittensor/  
> **Demo Video (`1:45` Spoken Walkthrough, 1280×720 H.264):** https://github.com/zuhalsicim/subverify-bittensor/releases/download/v1.0.0/subverify-demo.mp4  
> **Verified Live Finney Audit Snapshot:** [`artifacts/live-finney-audit.json`](artifacts/live-finney-audit.json) · **SARIF 2.1.0 CI Report:** [`artifacts/subverify-audit.sarif`](artifacts/subverify-audit.sarif)

---

## Why SubVerify?

Bittensor subnet owners and validator engineers face five recurring failure modes that silently break incentive alignment on Mainnet:
1. **`u16` Weight-Quantization Underflow & Rank Inversions (`BT001`):** Float64 validator scores can underflow tail miners to `0` or collapse ordinal rankings after `0..65535` `u16` quantization (`convert_weights_and_uids_for_emit`).
2. **Validator Weight-Copying & Commit-Reveal Gaps (`BT002`):** Copycat validators free-ride on honest validators when `commit_reveal_weights_enabled` is disabled or hyperparameters drift.
3. **Sybil & Cartel Emission Gaming (`BT003` / `BT004`):** Incentive formulas must be stress-tested against Sybil miner splitting and colluding validator cartels (`20% / 33% / 49%` stake) before launch.
4. **Heavyweight SDK Friction:** Inspecting live Finney/Testnet metagraphs in CI often fails due to compiled Substrate dependencies. **SubVerify** ships a **zero-dependency pure-Python SCALE decoder** talking directly to official Subtensor HTTPS JSON-RPC (`subnetInfo_getSelectiveMetagraph`).
5. **Underpowered Validator Upgrades (`BT005`):** Subnet teams ship noisy reward-function changes on small evaluation sets without statistical power. SubVerify adds an **exact paired binomial sign test & 95% CI release gate (`SHIP` / `HOLD` / `INCONCLUSIVE`)**.

---

## Real Live Bittensor Finney Mainnet Audit Findings (Dec 27, 2026)

Captured live from **`https://entrypoint-finney.opentensor.ai:443`** (Block `#9,815,879`, `146` active subnets, `spec v602`, lock cost `295.19 TAO`) and **`https://test.finney.opentensor.ai:443`** (Block `#8,754,231`):

| Live Finney Subnet | UIDs | Validator Permits | Validator Stake | Nakamoto-50 | Stake Gini | Commit-Reveal | Live SubVerify SARIF Finding |
|---|---:|---:|---:|---:|---:|---|---|
| **SN1 — Apex** (Macrocosmos) | `256` | `11` | `2,383,922 TAO` | `1` | `0.8117` | `True` | `[BT004]` High stake concentration |
| **SN18 — Zeus** (Orpheus-AI) | `257` | `7` | `3,722,197 TAO` | `1` | `0.7244` | `True` | `[BT004]` High stake concentration |
| **SN64 — Chutes** | `256` | `22` | `3,692,515 TAO` | `2` | `0.7980` | **`False`** | **`[BT002]` Commit-reveal disabled** + `[BT004]` |

**Adversarial Yuma Consensus & Release Gate Verification:**
- **Cartel Stress Test (`20% / 33% / 49%` stake, `kappa=0.5`):** `0.0000` emission leaked to malicious miner across all sub-`kappa` coalitions (`cartel_all_resisted: true`).
- **Sybil Split-Gain Test:** `0.0000` split gain (`sybil_resistant: true`).
- **Weight-Copying Collusion Detector:** Caught exact copycat pair `V0 ↔ V3` (`cosine = 1.000000`, `JS = 0.0`).
- **Exact Paired Release Gate:** `+12` discordant net wins on 60 tasks → **`SHIP`** (`p = 0.004181`); small noisy 20-task run → **`INCONCLUSIVE`**.

---

## Quickstart (Zero External Dependencies — Python >= 3.10)

```bash
PYTHONPATH=src python -m unittest -v tests/test_subverify.py          # 6/6 suites PASS in 2 ms
PYTHONPATH=src python -m subverify.cli snapshot --subnets 1,18,64     # Live Finney + Testnet audit -> JSON + SARIF 2.1.0
PYTHONPATH=src python -m subverify.cli audit --netuid 64              # Audit any live Finney/Testnet subnet
PYTHONPATH=src python -m subverify.cli adversarial                    # Run Yuma Cartel + Sybil + u16 stress suite
PYTHONPATH=src python -m subverify.cli mcp                            # Start 6-tool stdio MCP server for Bittensor AI agents
```

### MCP Integration (`subverify mcp` — 6 Bittensor Agent Tools)
`bt_chain_status` · `bt_audit_subnet` · `bt_verify_u16_weights` · `bt_simulate_yuma` · `bt_adversarial_suite` · `bt_release_gate`

---

## License
MIT License — see [`LICENSE`](LICENSE).

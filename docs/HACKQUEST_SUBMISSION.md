# 2026 Bittensor Global Hackathon — Ready-to-Paste HackQuest Submission Pack

**Hackathon:** 2026 Bittensor Global Hackathon (https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)  
**Target Track:** **Developer Tools & Infrastructure ($3,000 pool + Community Prizes)**  
**Deadline:** January 12, 2027 (23:59 UTC)

---

## Project Title
`SubVerify — Zero-Dependency Bittensor Metagraph Auditor, Yuma Consensus Adversarial Lab, u16 Weight Verifier & Exact Release Gate`

## Tagline
`Audit live Finney/Testnet subnets in 2 seconds with zero dependencies, stress-test Yuma Consensus against cartels & weight-copying, catch u16 quantization underflow, and gate validator upgrades with exact statistics + SARIF 2.1.0 & MCP.`

## Links
- **GitHub Repository:** `https://github.com/zuhalsicim/subverify-bittensor`
- **Live Interactive Web Observatory:** `https://zuhalsicimkaradavut.com/subverify-bittensor/`
- **Demo Video (1:45 Spoken H.264):** `https://github.com/zuhalsicim/subverify-bittensor/releases/download/v1.0.0/subverify-demo.mp4`

## Project Description
**SubVerify** is a zero-dependency Python 3.10+ verification suite, CLI, 6-tool MCP server, SARIF 2.1.0 CI gate, and live interactive web observatory built for Bittensor subnet owners, validator engineers, and researchers:

1. **Zero-Dependency Live Finney & Testnet SCALE Metagraph Decoder (`subverify.scale_rpc`):** Talks directly to official Subtensor HTTPS JSON-RPC (`subnetInfo_getSelectiveMetagraph`, `subnetInfo_getAllDynamicInfo`, `subnetInfo_getLockCost`) with zero compiled Substrate dependencies. Live verified on Finney Block `#9,815,879` (`146` active subnets) and Testnet Block `#8,754,231`, auditing **SN1 (Apex)**, **SN18 (Zeus)**, and **SN64 (Chutes)**—surfacing real live findings including Nakamoto-50 concentration (`1–2`), Gini (`0.72–0.81`), and `commit_reveal_weights_enabled=False` on SN64 (`BT002`).
2. **Exact `u16` Weight-Quantization Auditor (`BT001`):** Mirrors Bittensor `0..65535` max-normalized quantization to catch tail-miner underflow-to-zero, ordinal rank inversions, NaN/Inf weights, and `min_allowed_weights` violations before `set_weights` burns validator rate-limits.
3. **Yuma Consensus Adversarial Stress Lab (`BT002–BT004`):** Exact epoch simulator (`kappa` clipping, ranks, trust, incentives, EMA & liquid-alpha bonds, dividends) running automated `20% / 33% / 49%` cartel attacks, Sybil split-gain checks, and pairwise cosine/JS-divergence validator weight-copying detection.
4. **Exact Paired Validator Release Gate (`BT005`):** Uses an exact two-sided binomial sign test + 95% confidence interval (`SHIP` / `HOLD` / `INCONCLUSIVE`) so subnet teams never deploy underpowered or regressive scoring updates.
5. **6-Tool MCP Server (`subverify mcp`) & SARIF 2.1.0 CI Gate:** Plugs directly into Claude Code, Cursor, Codex, and GitHub Actions.

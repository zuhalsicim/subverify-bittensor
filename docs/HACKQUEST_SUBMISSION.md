# 2026 Bittensor Global Hackathon - SubVerify project overview

**Hackathon:** 2026 Bittensor Global Hackathon (https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

**Target Track:** Developer Tools & Infrastructure ($3,000 pool including community prizes)

**Submission deadline:** January 19, 2027, 23:59 UTC+8 (15:59 UTC, 16:59 CET).

## Project title
SubVerify - Read-only Bittensor Metagraph Audit & Validator Release Gate

## Tagline
Zero-dependency Python CLI and browser observatory for recorded subnet health diagnostics, u16 weight checks, illustrative consensus scenarios and evidence-led release decisions.

## Links
- **GitHub repository:** https://github.com/zuhalsicim/subverify-bittensor
- **Interactive web observatory:** https://zuhalsicimkaradavut.com/subverify-bittensor/
- **Existing overview video:** https://github.com/zuhalsicim/subverify-bittensor/releases/download/v1.0.0/subverify-demo.mp4 (93.646-second synthetic-narration slide deck, H.264, not a recorded interactive walkthrough)
- **Recorded data:** https://github.com/zuhalsicim/subverify-bittensor/blob/main/artifacts/live-finney-audit.json
- **Recorded SARIF:** https://github.com/zuhalsicim/subverify-bittensor/blob/main/artifacts/subverify-audit.sarif

## Project description
SubVerify is a Python 3.10+ standard-library CLI, six-tool stdio MCP interface, static browser observatory and SARIF 2.1.0 diagnostic exporter for subnet developers.

1. The CLI queries public read-only Subtensor HTTPS JSON-RPC and parses selected SCALE fields without a compiled SDK dependency. A December 27 sample contains Finney audits for SN1, SN18 and SN64 and Testnet chain status. SN1/SN18 report block 9,815,879, SN64 block 9,815,880. RPC fields are fetched sequentially and not block pinned.
2. The browser displays the bundled timestamped metrics and can separately ping the current chain head. A head ping does not refresh its audit table. It validates local u16 weight and statistical inputs.
3. The included consensus scenarios are simplified offline synthetic fixtures, not a verified replica of the production runtime. Concentration and correlation indicators do not prove wrongdoing.
4. The paired release gate compares baseline/candidate pass outcomes with an exact two-sided binomial sign-test p-value and an approximate confidence interval. The historical December 27 artifact uses a paired Wald interval; the improved implementation uses Bonferroni-adjusted marginal Wilson components. The interval is approximate, assumes independent paired tasks, and is not an exact confidence interval.
5. The structured JSON/SARIF output, CLI and stdio MCP interface support reproducible local reviews. No wallet, signing or on-chain transaction is necessary for the local examples; Track 2 does not require deployment of a subnet.

The GitHub repository is MIT-licensed. No production parity, guaranteed security, investment returns, verified deployment outcome or code-scanning upload is claimed.

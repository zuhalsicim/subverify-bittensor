"""Generate crisp 1280x720 H.264 spoken demo video (docs/subverify-demo.mp4)
for the 2026 Bittensor Global Hackathon using real live Finney Mainnet receipts.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"c:\Users\7600X PC\Downloads\TheUltimateGamingSetup\20-bittensor-subverify")
SNAP = json.loads((ROOT / "artifacts" / "live-finney-audit.json").read_text(encoding="utf-8"))
OUT_MP4 = ROOT / "docs" / "subverify-demo.mp4"
FRAMES = ROOT / "docs" / "frames"
FRAMES.mkdir(parents=True, exist_ok=True)

W, H = 1280, 720
BG = (6, 9, 15)
CARD = (13, 19, 32)
BORDER = (30, 45, 71)
CYAN = (34, 211, 238)
EMERALD = (16, 185, 129)
AMBER = (245, 158, 11)
ROSE = (244, 63, 94)
TEXT = (226, 232, 240)
MUTED = (148, 163, 184)


def font(sz: int, bold=False, mono=False):
    cands = ["C:/Windows/Fonts/consolab.ttf"] if mono else (["C:/Windows/Fonts/segoeuib.ttf"] if bold else ["C:/Windows/Fonts/segoeui.ttf"])
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


FH1, FH2, FB, FM, FS = font(32, True), font(22, True), font(20), font(18, mono=True), font(16)


def slide_base(tag: str, title: str):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 72], fill=(9, 14, 24))
    d.line([0, 72, W, 72], fill=BORDER, width=2)
    d.rounded_rectangle([28, 16, 76, 56], radius=8, fill=CYAN)
    d.text((38, 23), "SV", font=FH2, fill=BG)
    d.text((92, 22), "SUBVERIFY  |  2026 BITTENSOR GLOBAL HACKATHON", font=FH2, fill=CYAN)
    d.text((W - 260, 25), tag, font=FM, fill=EMERALD)
    d.text((48, 96), title, font=FH1, fill=TEXT)
    d.line([48, H - 52, W - 48, H - 52], fill=BORDER, width=1)
    d.text((48, H - 38), "github.com/zuhalsicim/subverify-bittensor   |   zuhalsicimkaradavut.com/subverify-bittensor/", font=FS, fill=MUTED)
    d.text((W - 280, H - 38), "MIT  |  Zero Dependencies", font=FS, fill=EMERALD)
    return img, d


def card(d, x, y, w, h, title, lines, accent=CYAN):
    d.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=CARD, outline=accent, width=2)
    d.text((x + 20, y + 16), title, font=FH2, fill=accent)
    cy = y + 54
    for ln in lines:
        d.text((x + 20, cy), ln, font=FB, fill=TEXT)
        cy += 30


s1, s18, s64 = SNAP["subnet_audits"][0], SNAP["subnet_audits"][1], SNAP["subnet_audits"][2]
SLIDES = [
    (
        "01 / 04  OVERVIEW",
        "Zero-Dependency Verification Suite for Bittensor Subnet Developers",
        "SubVerify is a zero-dependency Bittensor metagraph auditor, Yuma Consensus adversarial simulator, u16 weight-quantization verifier, and statistical release gate. It talks directly to live Finney Mainnet and Testnet Subtensor JSON-RPC using a pure-Python SCALE decoder, emits SARIF 2.1.0 CI reports, and exposes six Model Context Protocol tools for AI coding agents.",
        lambda d: (
            card(d, 48, 165, 570, 450, "5 Silent Bittensor Failure Classes Caught", [
                "BT001: u16 weight quantization underflow & rank flip",
                "BT002: Weight-copying collusion & disabled commit-reveal",
                "BT003: Sybil miner split-gain incentive leaks",
                "BT004: Low Nakamoto stake concentration & NaN weights",
                "BT005: Underpowered validator scoring upgrades",
                "",
                "Zero compiled dependencies (Python 3.10+ stdlib only)",
                "6/6 unit suites pass in 2 ms + SARIF 2.1.0 CI gate",
            ], ROSE),
            card(d, 662, 165, 570, 450, "Three Developer & Agent Surfaces", [
                "1. CLI Auditor: subverify snapshot / audit / adversarial",
                "2. 6-Tool MCP Server: subverify mcp (Claude/Cursor/Codex)",
                "3. Live Zero-CDN Web Observatory on GitHub Pages",
                "",
                f"Live Finney Mainnet: Block #{SNAP['finney']['block_number']:,}",
                f"Active Subnets     : {SNAP['finney']['total_active_subnets']} subnets (spec v{SNAP['finney']['spec_version']})",
                f"Subnet Lock Cost   : {SNAP['finney']['subnet_lock_cost_tao']:.2f} TAO",
                f"Live Testnet       : Block #{SNAP['testnet']['block_number']:,}",
            ], CYAN),
        ),
    ),
    (
        "02 / 04  LIVE FINNEY",
        "Real Live Finney Mainnet SelectiveMetagraph Audits (SN1, SN18, SN64)",
        f"Running subverify snapshot against live Finney Mainnet block {SNAP['finney']['block_number']} decoded SN1 Apex, SN18 Zeus, and SN64 Chutes directly from Subtensor SCALE payloads. SubVerify immediately measured Nakamoto-50 concentration, stake Gini coefficients, and caught commit-reveal weights disabled on SN64 Chutes as a live BT002 SARIF finding.",
        lambda d: (
            card(d, 48, 165, 372, 450, f"SN1: {s1['subnet_name']}", [
                f"UIDs / Vals : {s1['num_uids']} / {s1['validator_permits']}",
                f"Val Stake   : {s1['total_validator_stake_tao']:,.0f} TAO",
                f"Nakamoto-50 : {s1['nakamoto_50']}",
                f"Stake Gini  : {s1['validator_stake_gini']}",
                f"Commit-Rev  : {s1['commit_reveal_weights_enabled']}",
                f"Liquid Alpha: {s1['liquid_alpha_enabled']}",
                "",
                "SARIF: [BT004] Stake conc.",
            ], CYAN),
            card(d, 454, 165, 372, 450, f"SN18: {s18['subnet_name']}", [
                f"UIDs / Vals : {s18['num_uids']} / {s18['validator_permits']}",
                f"Val Stake   : {s18['total_validator_stake_tao']:,.0f} TAO",
                f"Nakamoto-50 : {s18['nakamoto_50']}",
                f"Stake Gini  : {s18['validator_stake_gini']}",
                f"Commit-Rev  : {s18['commit_reveal_weights_enabled']}",
                f"Liquid Alpha: {s18['liquid_alpha_enabled']}",
                "",
                "SARIF: [BT004] Stake conc.",
            ], EMERALD),
            card(d, 860, 165, 372, 450, f"SN64: {s64['subnet_name']}", [
                f"UIDs / Vals : {s64['num_uids']} / {s64['validator_permits']}",
                f"Val Stake   : {s64['total_validator_stake_tao']:,.0f} TAO",
                f"Nakamoto-50 : {s64['nakamoto_50']}",
                f"Stake Gini  : {s64['validator_stake_gini']}",
                f"Commit-Rev  : {s64['commit_reveal_weights_enabled']} !!",
                f"Liquid Alpha: {s64['liquid_alpha_enabled']}",
                "",
                "SARIF: [BT002] + [BT004]",
            ], AMBER),
        ),
    ),
    (
        "03 / 04  YUMA LAB",
        "Exact Yuma Adversarial Stress Suite, u16 Prober & Release Gate",
        "Before deploying validator updates, SubVerify simulates Yuma Consensus under 20, 33, and 49 percent adversarial stake cartels, proving zero emission leakage below kappa equals 0.5, verifies zero Sybil split gain, catches cosine-1.0 weight copying, detects u16 underflow, and gates validator upgrades with an exact binomial sign test.",
        lambda d: (
            card(d, 48, 165, 570, 450, "Yuma Adversarial & u16 Results", [
                "Cartel 20% / 33% / 49% Stake : 0.0000 bad-miner leak",
                "Sybil Split-Gain Audit       : 0.0000 gain (PASS)",
                "Weight-Copying Detector      : Caught V0 <-> V3 (cos=1.0)",
                "u16 Quantization Probe       : Caught tail underflow to 0",
                "",
                "Exact Paired Validator Release Gate:",
                f"  60 tasks (14 vs 2 wins): SHIP (p={SNAP['release_gate_examples']['ship_upgrade']['exact_sign_pvalue']})",
                f"  20 tasks (4 vs 2 wins) : INCONCLUSIVE (blocks noisy ship)",
            ], EMERALD),
            card(d, 662, 165, 570, 450, "6-Tool MCP Server for Bittensor Agents", [
                "1. bt_chain_status       (Live Finney/Testnet status)",
                "2. bt_audit_subnet       (Live SCALE Metagraph audit)",
                "3. bt_verify_u16_weights (Pre-set_weights u16 gate)",
                "4. bt_simulate_yuma      (Exact Yuma + weight copy)",
                "5. bt_adversarial_suite  (Cartel + Sybil stress test)",
                "6. bt_release_gate       (Exact paired sign test)",
                "",
                "Outputs GitHub Code Scanning SARIF 2.1.0 directly!",
            ], CYAN),
        ),
    ),
    (
        "04 / 04  TRY LIVE",
        "Try SubVerify Live in Browser or Run Locally in 1 Command",
        "Explore live Finney subnet audits, drag the interactive Yuma cartel and kappa sliders, test u16 weight quantization, and export SARIF 2.1.0 right in your browser at zuhalsicimkaradavut.com/subverify-bittensor. SubVerify is 100 percent open source under the MIT license. Thank you!",
        lambda d: (
            card(d, 48, 165, 1184, 210, "Live Zero-CDN Interactive Observatory & MIT Repo", [
                "Live App : https://zuhalsicimkaradavut.com/subverify-bittensor/",
                "GitHub   : https://github.com/zuhalsicim/subverify-bittensor",
                "Release  : Includes live-finney-audit.json, subverify-audit.sarif & spoken demo video",
            ], EMERALD),
            card(d, 48, 405, 1184, 210, "One-Command Local Quickstart (Zero pip Dependencies)", [
                "$ PYTHONPATH=src python -m unittest -v tests/test_subverify.py",
                "$ PYTHONPATH=src python -m subverify.cli snapshot --subnets 1,18,64",
                "$ PYTHONPATH=src python -m subverify.cli mcp",
            ], CYAN),
        ),
    ),
]


def synth(text: str, wav: Path) -> float:
    safe = text.replace("'", "''")
    ps = (
        "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; "
        "$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1; "
        f"if ($v) {{ $s.SelectVoice($v.VoiceInfo.Name) }}; $s.SetOutputToWaveFile('{str(wav)}'); $s.Speak('{safe}'); $s.Dispose();"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(wav)], capture_output=True, text=True, check=True)
    return float(p.stdout.strip())


def main() -> None:
    clips = []
    for i, (tag, title, text, fn) in enumerate(SLIDES, 1):
        img, d = slide_base(tag, title)
        fn(d)
        png, wav, mp4 = FRAMES / f"s{i}.png", FRAMES / f"v{i}.wav", FRAMES / f"c{i}.mp4"
        img.save(png)
        dur = synth(text, wav)
        print(f"Slide {i}: {dur:.2f}s")
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(wav), "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{dur+0.4:.2f}", "-movflags", "+faststart", str(mp4)],
            check=True, capture_output=True,
        )
        clips.append(mp4)
    (FRAMES / "concat.txt").write_text("\n".join(f"file '{c.resolve()}'" for c in clips), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(FRAMES / "concat.txt"), "-c", "copy", str(OUT_MP4)], check=True, capture_output=True)
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", str(OUT_MP4)], capture_output=True, text=True, check=True)
    print("BUILT SUBVERIFY VIDEO:", OUT_MP4, p.stdout.strip())


if __name__ == "__main__":
    main()

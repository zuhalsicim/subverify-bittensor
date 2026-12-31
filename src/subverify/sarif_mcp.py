"""SARIF 2.1.0 CI Report Generator & 6-Tool Stdio MCP Server for Bittensor Subnet Developers."""
from __future__ import annotations

import json
import sys
from typing import Any

from .scale_rpc import fetch_chain_status, fetch_live_subnet_metagraph
from .stats_gate import audit_live_metagraph, paired_validator_release_gate
from .yuma import detect_weight_copying, quantize_weights_u16, run_adversarial_yuma_suite, yuma_consensus_step

SUBVERIFY_MCP_TOOLS = [
    {
        "name": "bt_chain_status",
        "description": "Query live Bittensor Finney Mainnet or Testnet Subtensor block height, runtime version, peer count, active subnet count, and subnet lock cost (TAO).",
        "inputSchema": {"type": "object", "properties": {"network": {"type": "string", "enum": ["finney", "testnet"], "default": "finney"}}},
    },
    {
        "name": "bt_audit_subnet",
        "description": "Fetch and SCALE-decode a live Bittensor subnet SelectiveMetagraph and compute Nakamoto-50/33, Gini, HHI, commit-reveal hygiene, and zero-emission UIDs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "netuid": {"type": "integer", "default": 1},
                "network": {"type": "string", "enum": ["finney", "testnet"], "default": "finney"},
            },
            "required": ["netuid"],
        },
    },
    {
        "name": "bt_verify_u16_weights",
        "description": "Verify float64 validator weights under Bittensor u16 quantization (0..65535), catching underflow-to-zero, rank inversions, NaN/Inf, and min_allowed_weights violations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights": {"type": "array", "items": {"type": "number"}},
                "min_allowed_weights": {"type": "integer", "default": 1},
            },
            "required": ["weights"],
        },
    },
    {
        "name": "bt_simulate_yuma",
        "description": "Simulate one Bittensor Yuma Consensus epoch (kappa clipping, ranks, trust, incentives, liquid-alpha bonds, dividends) and detect validator weight copying.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "stakes": {"type": "array", "items": {"type": "number"}},
                "weight_matrix": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                "kappa": {"type": "number", "default": 0.5},
            },
            "required": ["stakes", "weight_matrix"],
        },
    },
    {
        "name": "bt_adversarial_suite",
        "description": "Run Bittensor adversarial Yuma Consensus stress suite (20%/33%/49% cartel attacks, Sybil split-gain test, weight-copying detection, u16 underflow probe).",
        "inputSchema": {"type": "object", "properties": {"kappa": {"type": "number", "default": 0.5}}},
    },
    {
        "name": "bt_release_gate",
        "description": "Run an exact paired binomial sign test and approximate 95% Wilson-component interval release gate (SHIP / HOLD / INCONCLUSIVE) comparing baseline vs candidate validator scoring outputs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "baseline_pass": {"type": "array", "items": {"type": "boolean"}},
                "candidate_pass": {"type": "array", "items": {"type": "boolean"}},
            },
            "required": ["baseline_pass", "candidate_pass"],
        },
    },
]


def build_sarif(subnet_audits: list[dict[str, Any]], adversarial: dict[str, Any] | None = None) -> dict[str, Any]:
    rules = [
        {"id": "BT001", "name": "U16WeightQuantizationCollapse", "shortDescription": {"text": "Validator float64 weights underflow or invert ranks under u16 quantization."}},
        {"id": "BT002", "name": "WeightCopyingExposure", "shortDescription": {"text": "Subnet lacks commit-reveal protection or exhibits validator weight-copying collusion."}},
        {"id": "BT003", "name": "SybilSplitGainViolation", "shortDescription": {"text": "Incentive mechanism rewards Sybil miner splitting."}},
        {"id": "BT004", "name": "ValidatorStakeConcentration", "shortDescription": {"text": "Low Nakamoto-50 validator stake concentration or invalid weight values."}},
        {"id": "BT005", "name": "ZeroEmissionUidStarvation", "shortDescription": {"text": "High fraction of registered UIDs receive zero emission."}},
    ]
    results = []
    for sa in subnet_audits:
        for f in sa.get("findings") or []:
            results.append({
                "ruleId": f["ruleId"],
                "level": f["level"],
                "message": {"text": f["message"]},
                "properties": {"netuid": sa["netuid"], "subnet": sa["subnet_name"]},
            })
    if adversarial:
        if not adversarial.get("cartel_all_resisted"):
            results.append({"ruleId": "BT004", "level": "error", "message": {"text": "Yuma Consensus failed to clip adversarial cartel stake below kappa."}})
        if not adversarial.get("sybil_resistant"):
            results.append({"ruleId": "BT003", "level": "error", "message": {"text": f"Sybil split gain non-zero: {adversarial.get('sybil_split_gain')}"}})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "SubVerify Bittensor Subnet Auditor",
                    "version": "1.0.0",
                    "informationUri": "https://github.com/zuhalsicim/subverify-bittensor",
                    "rules": rules,
                }
            },
            "results": results,
        }],
    }


def dispatch_mcp(msg: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0"}}
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "subverify-bittensor", "version": "1.0.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": SUBVERIFY_MCP_TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "bt_chain_status":
                out = fetch_chain_status(args.get("network", "finney"))
            elif name == "bt_audit_subnet":
                meta = fetch_live_subnet_metagraph(int(args.get("netuid", 1)), args.get("network", "finney"))
                out = audit_live_metagraph(meta)
            elif name == "bt_verify_u16_weights":
                out = quantize_weights_u16(args["weights"], min_allowed_weights=int(args.get("min_allowed_weights", 1)))
            elif name == "bt_simulate_yuma":
                y = yuma_consensus_step(args["stakes"], args["weight_matrix"], kappa=float(args.get("kappa", 0.5)))
                c = detect_weight_copying(args["weight_matrix"])
                out = {"yuma": {k: v for k, v in y.items() if k != "bonds"}, "weight_copying": c}
            elif name == "bt_adversarial_suite":
                out = run_adversarial_yuma_suite(kappa=float(args.get("kappa", 0.5)))
            elif name == "bt_release_gate":
                out = paired_validator_release_gate(args["baseline_pass"], args["candidate_pass"])
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
            return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(out, indent=2)}], "isError": False}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps({"error": str(exc)})}], "isError": True}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown method: {method}"}}


def run_mcp_stdio() -> None:
    for line in sys.stdin:
        s = line.strip()
        if not s:
            continue
        try:
            reply = dispatch_mcp(json.loads(s))
            if reply is not None:
                sys.stdout.write(json.dumps(reply) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n")
            sys.stdout.flush()

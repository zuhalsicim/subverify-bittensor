import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from subverify.scale_rpc import ScaleReader, decode_single_selective_field
from subverify.yuma import (
    quantize_weights_u16,
    yuma_consensus_step,
    detect_weight_copying,
    run_adversarial_yuma_suite,
)
from subverify.stats_gate import (
    nakamoto_coefficient,
    gini_coefficient,
    hhi_index,
    audit_live_metagraph,
    paired_validator_release_gate,
)
from subverify.sarif_mcp import build_sarif, dispatch_mcp, SUBVERIFY_MCP_TOOLS


class TestSubVerify(unittest.TestCase):
    def test_scale_compact_and_selective_decoder(self):
        # Compact 1-byte (0..63), 2-byte (64..16383), and bool vec
        r = ScaleReader(bytes([4, 0x05, 0x01]))  # 1, (0x0105 >> 2 = 65)
        self.assertEqual(r.read_compact(), 1)
        self.assertEqual(r.read_compact(), 65)

        # Simulated SelectiveMetagraph payload with netuid=1 and field 2 = Some(compact 42)
        payload = bytes([1, 4, 0, 1, 42 << 2])
        self.assertEqual(decode_single_selective_field(payload, 0, "compact"), 1)
        self.assertEqual(decode_single_selective_field(payload, 2, "compact"), 42)

    def test_u16_quantization_underflow_and_invalid_weights(self):
        clean = quantize_weights_u16([0.5, 0.3, 0.15, 0.05], min_allowed_weights=4)
        self.assertTrue(clean["ok"])
        self.assertEqual(clean["underflowed_uids"], [])
        self.assertEqual(clean["rank_preservation"], 1.0)

        # Tiny tail miner weight 1e-6 underflows to 0 under u16!
        uf = quantize_weights_u16([0.9999, 5e-5, 4e-5, 1e-6], min_allowed_weights=4)
        self.assertFalse(uf["ok"])
        self.assertIn(3, uf["underflowed_uids"])

        # NaN / negative rejected immediately
        bad = quantize_weights_u16([0.5, float("nan"), -0.1])
        self.assertFalse(bad["ok"])

    def test_yuma_adversarial_cartel_sybil_and_weight_copying(self):
        adv = run_adversarial_yuma_suite(kappa=0.5)
        self.assertTrue(adv["cartel_all_resisted"])
        self.assertTrue(adv["sybil_resistant"])
        self.assertTrue(adv["weight_copying_demo"]["collusion_detected"])
        self.assertEqual(adv["weight_copying_demo"]["suspect_pairs"][0]["validator_a"], 0)
        self.assertEqual(adv["weight_copying_demo"]["suspect_pairs"][0]["validator_b"], 3)

        # Direct Yuma step conserves incentive & dividend sums to 1.0
        step = yuma_consensus_step([100.0, 200.0, 300.0], [[0.7, 0.3], [0.6, 0.4], [0.5, 0.5]])
        self.assertAlmostEqual(sum(step["incentives"]), 1.0, places=4)
        self.assertAlmostEqual(sum(step["dividends"]), 1.0, places=4)

        # Independent validators have no weight-copying collusion
        clean_copy = detect_weight_copying([[0.9, 0.1, 0.0], [0.1, 0.8, 0.1], [0.2, 0.2, 0.6]])
        self.assertFalse(clean_copy["collusion_detected"])

    def test_concentration_metrics_and_metagraph_audit(self):
        self.assertEqual(nakamoto_coefficient([60, 20, 10, 10], 0.50), 1)
        self.assertEqual(nakamoto_coefficient([25, 25, 25, 25], 0.50), 2)
        self.assertEqual(gini_coefficient([10, 10, 10, 10]), 0.0)
        self.assertAlmostEqual(hhi_index([50, 50]), 0.5, places=4)

        audit = audit_live_metagraph({
            "netuid": 99,
            "network": "testnet",
            "name": "TestSN",
            "block": 1000,
            "tempo": 360,
            "kappa_norm": 0.5,
            "min_allowed_weights": 1,
            "max_weights_limit": 65535,
            "commit_reveal_weights_enabled": False,
            "liquid_alpha_enabled": True,
            "num_uids": 6,
            "max_uids": 256,
            "active": [True] * 6,
            "validator_permit": [True, True, True, True, True, False],
            "total_stake_tao": [10000, 1000, 500, 300, 200, 0],
            "incentives_norm": [0, 0, 0, 0, 0, 1.0],
            "dividends_norm": [0.8, 0.1, 0.05, 0.03, 0.02, 0.0],
            "emission_tao": [1.0, 0.1, 0.0, 0.0, 0.0, 0.5],
        })
        rules = {f["ruleId"] for f in audit["findings"]}
        self.assertIn("BT002", rules)
        self.assertIn("BT004", rules)

    def test_exact_paired_release_gate(self):
        ship = paired_validator_release_gate(
            [True] * 30 + [False] * 14 + [True] * 1,
            [True] * 30 + [True] * 14 + [False] * 1,
        )
        self.assertEqual(ship["decision"], "SHIP")
        self.assertLess(ship["exact_sign_pvalue"], 0.01)

        hold = paired_validator_release_gate(
            [True] * 30 + [True] * 14 + [False] * 1,
            [True] * 30 + [False] * 14 + [True] * 1,
        )
        self.assertEqual(hold["decision"], "HOLD")

        noisy = paired_validator_release_gate([True, False, True, False], [True, True, False, False])
        self.assertEqual(noisy["decision"], "INCONCLUSIVE")

    def test_mcp_protocol_and_sarif(self):
        init = dispatch_mcp({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "subverify-bittensor")

        tools = dispatch_mcp({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        self.assertEqual(len(tools["result"]["tools"]), len(SUBVERIFY_MCP_TOOLS))
        self.assertEqual(len(SUBVERIFY_MCP_TOOLS), 6)

        adv_call = dispatch_mcp({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "bt_adversarial_suite", "arguments": {"kappa": 0.5}}})
        self.assertFalse(adv_call["result"]["isError"])

        sarif = build_sarif([], run_adversarial_yuma_suite())
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(sarif["runs"][0]["results"], [])


if __name__ == "__main__":
    unittest.main()

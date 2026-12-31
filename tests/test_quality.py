"""Offline reliability regressions; no wallet, network requests or real chain writes."""
from pathlib import Path
import math
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from subverify.scale_rpc import ScaleReader, decode_single_selective_field, subtensor_rpc
from subverify.stats_gate import paired_validator_release_gate, _binom_two_sided_pvalue

class TestQuality(unittest.TestCase):
    def test_scale_truncation_and_invalid_bool(self):
        for blob in (b"", bytes([2, 0, 0]), bytes([3])):
            with self.assertRaises(ValueError):
                ScaleReader(blob).read_compact()
        with self.assertRaises(ValueError):
            ScaleReader(bytes([2])).read_bool()
        with self.assertRaises(ValueError):
            decode_single_selective_field(bytes([2]), 0, "compact")
        with self.assertRaises(ValueError):
            decode_single_selective_field(bytes([1, 4, 2]), 1, "bool")

    def test_unsupported_network_never_opens_connection(self):
        with patch("urllib.request.urlopen") as mock:
            with self.assertRaises(ValueError):
                subtensor_rpc("system_chain", network="unsupported")
            mock.assert_not_called()

    def test_exact_pvalue_handles_large_discordance(self):
        self.assertAlmostEqual(_binom_two_sided_pvalue(14, 16), 0.004180908203125)
        self.assertEqual(_binom_two_sided_pvalue(1000, 2000), 1.0)
        self.assertGreater(_binom_two_sided_pvalue(940, 2000), 0)
        self.assertLess(_binom_two_sided_pvalue(940, 2000), 0.02)

    def test_interval_confidence_matches_alpha(self):
        baseline=[False]*14+[True]*2+[True]*38+[False]*6
        candidate=[True]*14+[False]*2+[True]*38+[False]*6
        wide=paired_validator_release_gate(baseline,candidate,alpha=0.01)
        regular=paired_validator_release_gate(baseline,candidate)
        self.assertLess(wide["confidence_interval"][0],regular["confidence_interval"][0])
        self.assertGreater(wide["confidence_interval"][1],regular["confidence_interval"][1])
        self.assertEqual(regular["ci_95"], regular["confidence_interval"])
        self.assertIsNone(wide["ci_95"])
        self.assertEqual(regular["decision"],"SHIP")
        self.assertEqual(wide["ci_method"], "paired_wilson_bonferroni_approximate")

    def test_interval_non_degenerate_at_boundary(self):
        for baseline,candidate in (([True]*44,[True]*44),([False]*44,[True]*44)):
            low,high=paired_validator_release_gate(baseline,candidate)["ci_95"]
            self.assertLess(low,high)
            self.assertGreaterEqual(low,-1)
            self.assertLessEqual(high,1)

    def test_invalid_statistical_inputs_rejected(self):
        for kwargs in ({"alpha":0},{"alpha":float("nan")},{"min_delta":-0.1},{"min_delta":1.1}):
            with self.assertRaises(ValueError):
                paired_validator_release_gate([False],[True],**kwargs)
        with self.assertRaises(ValueError):
            paired_validator_release_gate(["false"],[True])

if __name__ == "__main__":
    unittest.main()

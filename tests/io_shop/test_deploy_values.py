"""Guards on the production deployment values that the code cannot check itself."""

import pathlib
import re

VALUES = pathlib.Path(__file__).resolve().parents[2] / "deploy" / "values-production.yaml"


def _scale_down_stabilization_seconds():
    text = VALUES.read_text()
    match = re.search(r"^\s*scaleDownStabilizationSeconds:\s*(\d+)\s*$", text, re.MULTILINE)
    assert match, "scaleDownStabilizationSeconds missing from values-production.yaml"
    return int(match.group(1))


def test_scale_down_stabilization_window_prevents_flapping():
    # A window of 0 lets the autoscaler scale down on the low per-replica CPU
    # its own scale-up produced, so capacity flips between floor and ceiling
    # under a sustained ramp. Keep at least the Kubernetes default of 300s.
    assert _scale_down_stabilization_seconds() >= 300

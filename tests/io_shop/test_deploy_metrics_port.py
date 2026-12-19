"""The ServiceMonitor must select the metrics port by the name the deployment gives it.

A mismatch is not an error anywhere at runtime: Prometheus simply ends up with
an empty target list and the shop's metrics stop. This test makes the mismatch
fail in CI instead.
"""

import re
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"


def _values_port_name():
    text = (DEPLOY / "values-production.yaml").read_text()
    match = re.search(
        r"^metrics:\s*\n((?:[ \t]+.*\n?|[ \t]*\n)*)", text, re.MULTILINE
    )
    assert match, "values-production.yaml has no top-level metrics block"
    name = re.search(r"^\s+portName:\s*['\"]?([\w.-]+)['\"]?\s*$", match.group(1), re.MULTILINE)
    assert name, "metrics block in values-production.yaml has no portName"
    return name.group(1)


def _scrape_port_names():
    text = (DEPLOY / "scrape.yaml").read_text()
    return re.findall(r"^\s*-?\s*port:\s*['\"]?([\w.-]+)['\"]?\s*$", text, re.MULTILINE)


def test_scrape_selects_the_port_name_the_deployment_exposes():
    expected = _values_port_name()
    selected = _scrape_port_names()
    assert selected, "scrape.yaml selects no endpoint port"
    for name in selected:
        assert name == expected, (
            f"scrape.yaml selects port {name!r} but values-production.yaml "
            f"names the metrics port {expected!r}; Prometheus would scrape nothing"
        )

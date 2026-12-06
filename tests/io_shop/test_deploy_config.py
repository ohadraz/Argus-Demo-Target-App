"""The scrape config must select the metrics port by the name the deployment gives it.

The ServiceMonitor in deploy/scrape.yaml finds the shop's metrics endpoint by
port *name*. If that name drifts from `metrics.portName` in
deploy/values-production.yaml, Prometheus is not told anything is wrong: it
simply has no targets, and the shop's metrics stop. This test makes that drift
a CI failure instead of a silent gap.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VALUES = REPO_ROOT / "deploy" / "values-production.yaml"
SCRAPE = REPO_ROOT / "deploy" / "scrape.yaml"


def _strip_comment(line):
    return line.split("#", 1)[0].rstrip()


def _metrics_port_name(text):
    in_metrics = False
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line.strip():
            continue
        if not line.startswith((" ", "\t")):
            in_metrics = line.strip() == "metrics:"
            continue
        if in_metrics:
            match = re.match(r"\s+portName:\s*['\"]?([^'\"\s]+)", line)
            if match:
                return match.group(1)
    return None


def _scrape_port_names(text):
    names = []
    for raw in text.splitlines():
        line = _strip_comment(raw)
        match = re.match(r"\s*-?\s*port:\s*['\"]?([^'\"\s]+)", line)
        if match:
            names.append(match.group(1))
    return names


def test_values_declare_a_metrics_port_name():
    assert _metrics_port_name(VALUES.read_text()) is not None


def test_scrape_selects_the_metrics_port_by_its_deployed_name():
    port_name = _metrics_port_name(VALUES.read_text())
    scrape_ports = _scrape_port_names(SCRAPE.read_text())
    assert scrape_ports, "ServiceMonitor declares no endpoint ports"
    assert port_name in scrape_ports, (
        f"ServiceMonitor scrapes ports {scrape_ports} but the metrics port is "
        f"named {port_name!r} in values-production.yaml - Prometheus would "
        f"find no targets"
    )

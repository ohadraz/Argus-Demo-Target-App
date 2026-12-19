"""The scrape config and the deployment have to name the metrics port the same way.

The ServiceMonitor in deploy/scrape.yaml selects the endpoint to scrape by port
*name*, and the name is given by `metrics.portName` in
deploy/values-production.yaml. When they disagree nothing errors - Prometheus
simply has no targets and the shop's metrics stop. This test is the check that
keeps a rename in one file from shipping without the other.
"""

from __future__ import annotations

import re
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"


def _metrics_port_name() -> str:
    in_metrics_block = False
    for line in (DEPLOY / "values-production.yaml").read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            in_metrics_block = line.rstrip() == "metrics:"
            continue
        if in_metrics_block:
            match = re.match(r"\s+portName:\s*(\S+)\s*$", line)
            if match:
                return match.group(1).strip("'\"")
    raise AssertionError("values-production.yaml has no metrics.portName")


def _scrape_ports() -> list[str]:
    ports = []
    for line in (DEPLOY / "scrape.yaml").read_text().splitlines():
        match = re.match(r"\s*-?\s*port:\s*(\S+)\s*$", line)
        if match:
            ports.append(match.group(1).strip("'\""))
    return ports


def test_scrape_selects_the_port_name_the_deployment_gives_the_metrics_port():
    port_name = _metrics_port_name()
    ports = _scrape_ports()

    assert ports, "scrape.yaml selects no endpoint port"
    for port in ports:
        assert port == port_name, (
            f"scrape.yaml selects port {port!r} but values-production.yaml "
            f"names the metrics port {port_name!r}"
        )

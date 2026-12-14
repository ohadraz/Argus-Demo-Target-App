"""The ServiceMonitor must scrape the port name the deployment gives the metrics port.

The scrape config selects its target by port *name*; a name that matches no
port yields an empty target list and silently stops all metrics. Nothing at
deploy time checks the two agree, so this test does.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VALUES = REPO_ROOT / "deploy" / "values-production.yaml"
SCRAPE = REPO_ROOT / "deploy" / "scrape.yaml"


def _strip(value):
    value = value.split("#", 1)[0].strip()
    return value.strip("'\"")


def _metrics_port_name():
    in_metrics = False
    for raw in VALUES.read_text().splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            in_metrics = line.strip() == "metrics:"
            continue
        if in_metrics and line.strip().startswith("portName:"):
            return _strip(line.strip()[len("portName:"):])
    raise AssertionError("metrics.portName not found in values-production.yaml")


def _scrape_port_names():
    names = []
    for raw in SCRAPE.read_text().splitlines():
        stripped = raw.split("#", 1)[0].strip()
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if stripped.startswith("port:"):
            names.append(_strip(stripped[len("port:"):]))
    return names


def test_scrape_config_selects_the_deployed_metrics_port_name():
    port_name = _metrics_port_name()
    scrape_ports = _scrape_port_names()
    assert scrape_ports, "scrape.yaml has no endpoint port"
    for name in scrape_ports:
        assert name == port_name, (
            f"scrape.yaml scrapes port {name!r} but values-production.yaml "
            f"names the metrics port {port_name!r}; the target list would be empty"
        )

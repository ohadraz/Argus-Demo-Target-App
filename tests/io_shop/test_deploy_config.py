"""The scrape config must select the metrics port by the name the deployment gives it.

A ServiceMonitor endpoint whose port name matches no port on the Service is not
an error: Prometheus simply has no target, and metrics stop silently.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VALUES = REPO_ROOT / "deploy" / "values-production.yaml"
SCRAPE = REPO_ROOT / "deploy" / "scrape.yaml"


def _strip(value):
    value = value.split("#", 1)[0].strip()
    return value.strip("'\"")


def _configured_metrics_port_name():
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
            return _strip(line.split(":", 1)[1])
    raise AssertionError("metrics.portName not found in values-production.yaml")


def _scraped_port_names():
    names = []
    for raw in SCRAPE.read_text().splitlines():
        stripped = raw.split("#", 1)[0].strip()
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if stripped.startswith("port:"):
            names.append(_strip(stripped.split(":", 1)[1]))
    return names


def test_scrape_config_selects_the_configured_metrics_port_name():
    configured = _configured_metrics_port_name()
    scraped = _scraped_port_names()
    assert scraped, "scrape.yaml declares no endpoint port"
    for name in scraped:
        assert name == configured, (
            f"scrape.yaml scrapes port {name!r} but values-production.yaml names "
            f"the metrics port {configured!r}; the scrape would find no target"
        )

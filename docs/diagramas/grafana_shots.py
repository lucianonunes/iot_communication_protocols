"""Captura o dashboard do Grafana (tema claro) para o README. Uso: script <env> <saida>."""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

env = dict(
    line.split("=", 1)
    for line in Path(sys.argv[1]).read_text().splitlines()
    if "=" in line and not line.startswith("#")
)
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
BASE = "http://localhost:3000"
DASH = f"{BASE}/d/iotsim-overview/x?orgId=1&from=now-5m&to=now&theme=light&var-run_id=dev"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=2)
    page.goto(f"{BASE}/login")
    page.fill("input[name=user]", env["GRAFANA_USER"])
    page.fill("input[name=password]", env["GRAFANA_PASSWORD"])
    page.click("button[type=submit]")
    page.wait_for_url(lambda u: "/login" not in u, timeout=15000)

    page.goto(DASH + "&kiosk")
    page.wait_for_timeout(6000)
    page.screenshot(
        path=str(out / "grafana_dashboard.png"), clip={"x": 0, "y": 0, "width": 1600, "height": 560}
    )

    page.set_viewport_size({"width": 1400, "height": 560})
    for panel_id, name in [(1, "p50"), (2, "p95"), (3, "vazao")]:
        page.goto(
            f"{BASE}/d-solo/iotsim-overview/x?orgId=1&from=now-5m&to=now"
            f"&theme=light&var-run_id=dev&panelId={panel_id}"
        )
        page.wait_for_timeout(4000)
        page.screenshot(path=str(out / f"grafana_{name}.png"))
    browser.close()

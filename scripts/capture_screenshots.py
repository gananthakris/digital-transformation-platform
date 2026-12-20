"""Walk through the demo and capture README screenshots from a running instance.

Usage: uv run --with playwright python scripts/capture_screenshots.py http://127.0.0.1:8000
Starts from fresh data, so run it against a local instance. Set CHROMIUM_PATH to reuse an installed Chromium.
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parents[1] / "docs" / "media"


def call(path, body=None, who="morgan"):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "X-Persona": who},
                                 method="POST" if body is not None else "GET")
    return json.loads(urllib.request.urlopen(req).read())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    call("/api/demo/reset", {})
    with sync_playwright() as p:
        exe = os.environ.get("CHROMIUM_PATH")
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=2)

        def as_(who):
            page.goto(BASE)
            page.evaluate(f"localStorage.setItem('persona', '{who}')")

        as_("riley")
        page.goto(BASE)
        page.wait_for_selector("text=From the HR system")
        page.screenshot(path=OUT / "inbox.png")

        # New hire: critical group needs Security
        page.get_by_role("button", name="Start").first.click()
        page.wait_for_selector("text=Approval needed")
        run_url = page.url
        as_("ash")
        page.goto(run_url)
        page.wait_for_selector("text=Approval needed")
        page.fill("input[placeholder^='Note']", "Confirmed on the Cedar Falls operator roster")
        page.get_by_role("button", name="Approve").click()
        page.wait_for_selector("text=PI Vision")
        page.screenshot(path=OUT / "approval.png")

        # Service desk outage: the run fails at the device order and waits
        call("/api/systems/itsm/outage", {"down": True})
        as_("morgan")
        page.goto(run_url)
        page.get_by_role("button", name="Approve").click()
        page.wait_for_selector("text=failed:")
        page.screenshot(path=OUT / "failure.png")
        call("/api/systems/itsm/outage", {"down": False})
        page.get_by_role("button", name="Retry from step 7").click()
        page.wait_for_selector("text=All checks passed")
        page.screenshot(path=OUT / "completed.png", full_page=True)

        # Leaver and an access request waiting for someone else
        call("/api/runs", {"kind": "offboarding", "event_id": "HR-2204"}, who="riley")
        call("/api/runs", {"kind": "access", "employee_id": "E0612", "group": "billing-refunds",
                           "justification": "Covering refunds while Greg is on leave"}, who="morgan")
        as_("ash")
        page.goto(f"{BASE}/approvals")
        page.wait_for_selector("text=Add to billing-refunds")
        page.screenshot(path=OUT / "approvals.png")
        page.goto(f"{BASE}/audit")
        page.wait_for_selector("text=Chain intact")
        page.screenshot(path=OUT / "audit.png")
        page.goto(f"{BASE}/systems")
        page.wait_for_selector("text=Directory accounts")
        page.screenshot(path=OUT / "systems.png")
        browser.close()
    print(f"Saved screenshots to {OUT}")


if __name__ == "__main__":
    main()

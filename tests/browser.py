"""End-to-end checks on an isolated static server. Run with python tests/browser.py."""

import csv
import json
import os
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import Browser, Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
REPORT = json.loads((WEB / "report.json").read_text())


def check_overview(page: Page) -> None:
    expect(page.locator("#total")).to_have_text("89,945")
    expect(page.locator("#reset")).to_be_disabled()
    expect(page.locator("#groups tr")).to_have_count(7)
    page.locator("#group").select_option("stage")
    expect(page.locator("#groups tr")).to_have_count(4)
    page.locator("#group").select_option("region")
    expect(page.locator("#groups tr")).to_have_count(5)
    page.locator("#shares").click()
    expect(page.locator("#bars")).to_contain_text("100%")
    page.locator("#bars g").first.focus()
    expect(page.locator(".tip")).to_contain_text("North America · 31,537 records")
    page.keyboard.press("Escape")
    expect(page.locator(".tip")).to_be_hidden()
    page.locator("#ring li").nth(1).focus()
    expect(page.locator("#ring svg text").first).to_have_text("26,869")
    page.locator("#region").select_option("Europe")
    expect(page.locator("#barTitle")).to_have_text("Survival status by age group")
    expect(page.locator("#bars g")).to_have_count(7)
    page.locator("#stage").select_option("IV")
    page.locator("#age").select_option("30")
    rows = [row for row in REPORT["cohorts"] if
            (row["region"], row["stage"], row["age"]) == ("Europe", "IV", 30)]
    assert len(rows) == 1
    row = rows[0]
    total = row["survived"] + row["deceased"]
    expect(page.locator("#total")).to_have_text(f"{total:,}")
    expect(page.locator("#late")).to_have_text("100.0%")
    expect(page.locator("#survivedCount")).to_have_text(f"{row['survived']:,} records")
    with page.expect_download() as event:
        page.locator("#export").click()
    with event.value.path().open(encoding="utf-8-sig") as downloaded:
        assert list(csv.reader(downloaded)) == [
            ["Region", "Stage", "Age group", "Survived", "Deceased", "Total"],
            ["Europe", "IV", "30–39", str(row["survived"]), str(row["deceased"]), str(total)],
        ]
    page.locator("#reset").click()
    expect(page.locator("#total")).to_have_text("89,945")
    page.locator("#counts").click()
    page.locator("#theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.locator("#theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")


def check_models(page: Page) -> None:
    page.get_by_role("link", name="Model lab").click()
    expect(page.locator("#results tr")).to_have_count(4)
    experiment = REPORT["evaluation"]
    positives = experiment["test_survived"]
    negatives = experiment["test_size"] - positives
    for name, model in experiment["models"].items():
        page.locator("#classifier").select_option(label=name)
        for cutoff in (50, 0, 74, 75, 100):
            page.locator("#threshold").fill(str(cutoff))
            tp = model["thresholds"]["tp"][cutoff]
            fp = model["thresholds"]["fp"][cutoff]
            for key, expected in {"tp": tp, "fp": fp, "fn": positives - tp, "tn": negatives - fp}.items():
                expect(page.locator(f"#{key}")).to_have_text(f"{expected:,}")
            expect(page.locator("#cutoff")).to_have_text(f"{cutoff / 100:.2f}")
    page.get_by_role("link", name="Methodology").click()
    expect(page.locator("#hash")).to_have_text(REPORT["sha256"])
    page.go_back()
    expect(page.locator("#models")).to_be_visible()


def check_trial(page: Page) -> None:
    page.get_by_role("link", name="Follow-up").click()
    expect(page.locator("#participants")).to_have_text("929")
    expect(page.locator("#trialAuc")).to_have_text("0.632 ± 0.029")
    expect(page.locator("#curve svg")).to_be_visible()
    expect(page.locator("#bandRows tr")).to_have_count(5)
    for year, estimate, risk in [(1, "91.6%", "852"), (5, "56.4%", "511"), (3, "67.5%", "626")]:
        button = page.locator(f"[data-year='{year}']")
        button.click()
        expect(button).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#estimate")).to_have_text(estimate)
        expect(page.locator("#atRisk")).to_have_text(risk)
        expect(page.locator("#trialBrier")).to_have_text("0.2102")
        expect(page.locator("#curve svg")).to_have_attribute(
            "aria-label", f"Estimated survival at {year * 365} days is {estimate}"
        )


def check_layout(page: Page) -> None:
    pages = {
        "Overview": "Cohort overview",
        "Model lab": "Model lab",
        "Follow-up": "Survival over time",
        "Methodology": "Methodology",
    }
    for width in (320, 390, 600, 768, 912, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        for name, heading in pages.items():
            page.get_by_role("navigation").get_by_text(name, exact=True).click()
            # The previous view can still be visible before the hashchange handler runs.
            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, name)
            for table in page.locator(".scroll:visible").all():
                dims = table.evaluate("el => [el.scrollWidth, el.clientWidth]")
                assert dims[0] <= dims[1] + 1, (width, name, dims)


def check_offline(browser: Browser) -> None:
    """Load only the exported HTML bytes and exercise all four views without networking."""
    page = browser.new_page(color_scheme="light", offline=True)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("request", lambda request: requests.append(request.url))
    page.set_content((ROOT / "dist" / "CRC-Atlas.html").read_text(encoding="utf-8"))
    check_overview(page)
    check_models(page)
    check_trial(page)
    check_layout(page)
    assert not errors, errors
    assert not requests, requests
    page.close()


def run() -> None:
    handler = partial(SimpleHTTPRequestHandler, directory=str(WEB))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or shutil.which("chromium"))
        page = browser.new_page(color_scheme="light")
        errors = []
        requests = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("request", lambda req: requests.append(req.url))
        page.goto(url)
        check_overview(page)
        check_models(page)
        check_trial(page)
        check_layout(page)
        assert all(req.startswith(url) and "dataset.csv" not in req for req in requests)
        assert not errors, errors
        assert page.request.get(url + "dataset.csv").status == 404
        page.route("**/trial.json", lambda route: route.fulfill(json={"schema": 0}))
        page.goto(url + "#follow-up")
        page.reload()
        expect(page.locator("#trialStatus")).to_contain_text("Follow-up data unavailable")
        page.get_by_role("link", name="Overview", exact=True).click()
        expect(page.locator("#total")).to_have_text("89,945")
        page.route("**/report.json", lambda route: route.fulfill(json={"schema": 0}))
        page.reload()
        expect(page.locator("#loading")).to_contain_text("Analysis unavailable")
        expect(page.locator("#overview")).to_be_hidden()
        check_offline(browser)
        browser.close()
        server.shutdown()
        print("Passed overview, export, model thresholds, trial, navigation, layout, privacy, errors and offline checks.")


if __name__ == "__main__":
    run()

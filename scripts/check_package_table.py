"""Compare the table in the public demo with the pinned jose trace at phone width."""
import json
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
record = json.loads((root / "examples/npm-scoreboard/results/jose.json").read_text())
counts = {(op["operation"], op["algorithm"]): op["calls"] for op in record["operations"]}
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which("google-chrome"))
    page = browser.new_page(viewport={"width": 320, "height": 720})
    demo = (root / "docs/index.html").as_uri()
    page.goto(demo)
    source = "https://github.com/Abelo9996/quantum-anything/tree/61ac6bb0e05b22e0437539d39814278ea6b4779c/examples/vault-"
    expect(page.locator("#source")).to_have_attribute("href", source + "before")
    section = page.locator("#jose-operations")
    disclosure = section.locator("summary")
    table = section.get_by_role("table")
    expect(table).to_be_hidden()
    page.goto(demo + "#jose-operations")
    expect(table).to_be_visible()
    page.reload()
    expect(table).to_be_visible()
    revision = table.locator("caption a")
    expect(revision).to_have_text("jose " + record["commit_sha"][:7])
    expect(revision).to_have_attribute("href", "https://github.com/" + record["repo"]
                                       + "/commit/" + record["commit_sha"])
    for i, operation in enumerate(["keygen", "load", "sign", "verify"]):
        expected = [str(counts.get((operation, "ML-DSA-" + variant), 0)) for variant in ["44", "65", "87"]]
        expect(table.locator("tbody tr").nth(i).get_by_role("cell")).to_have_text(expected)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    disclosure.focus()
    disclosure.press("Enter")
    expect(table).to_be_hidden()
    disclosure.press("Enter")
    expect(table).to_be_visible()
    after = page.get_by_role("link", name="After migration")
    after.focus()
    after.press("Enter")
    expect(after).to_have_attribute("aria-current", "true")
    expect(page.locator("#source")).to_have_attribute("href", source + "after")
    page.goto(demo + "#jose-operations")
    expect(table).to_be_visible()
    expect(after).to_have_attribute("aria-current", "true")
    expect(page.locator("#transcript")).to_have_attribute("href", "assets/demo-after.txt")
    page.reload()
    expect(table).to_be_visible()
    expect(after).to_have_attribute("aria-current", "true")
    expect(page.locator("#transcript")).to_have_attribute("href", "assets/demo-after.txt")
    browser.close()

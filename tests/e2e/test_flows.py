"""Click-through tests in a real browser. Run against a running app:

    E2E_BASE_URL=http://localhost:8000 pytest tests/e2e -q

Skipped when E2E_BASE_URL is not set (CI has no database with the demo data).
"""

import os

import pytest

BASE = os.environ.get("E2E_BASE_URL")
pytestmark = pytest.mark.skipif(not BASE, reason="set E2E_BASE_URL to run browser tests")

EXAMPLE = "Which suppliers caused the most late shipments in Q3 2026?"


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture()
def page(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    yield pg
    ctx.close()


def test_every_page_loads_with_nav(page):
    for path, label in [("/", "Home"), ("/ask", "Ask"), ("/kpis", "KPIs"), ("/risk", "Risk"), ("/reports", "Reports")]:
        page.goto(BASE + path, wait_until="networkidle")
        assert page.locator(".nav-link").count() == 4
        assert "FlowSight" in page.title()
        if label != "Home":
            assert page.locator(".nav-link.active").inner_text() == label


def test_ask_example_shows_steps_answer_sql_data_chart(page):
    page.goto(BASE + "/ask", wait_until="networkidle")
    page.locator("button.row-link", has_text=EXAMPLE).first.click()
    page.wait_for_selector("[data-testid=answer] .t32")
    block = page.locator("[data-testid=answer]").first
    assert block.locator(".step").count() >= 3
    assert "SELECT" in block.locator(".code-block").first.inner_text().upper()
    assert block.locator(".ag-row").count() >= 1
    assert block.locator("canvas").count() >= 1
    block.get_by_role("button", name="Copy SQL").click()


def test_ask_rejects_too_short_question(page):
    page.goto(BASE + "/ask", wait_until="networkidle")
    box = page.get_by_label("Your question")
    box.fill("hi")
    page.get_by_role("button", name="Ask question").click()
    assert page.locator("[data-testid=answer]").count() == 0


def test_kpis_region_filter_changes_numbers(page):
    page.goto(BASE + "/kpis", wait_until="networkidle")
    page.wait_for_selector(".figure .big")
    before = page.locator(".figure .big").first.inner_text()
    page.get_by_label("Region").click()
    page.get_by_role("option", name="North").click()
    page.get_by_role("button", name="Apply filters").click()
    page.wait_for_function(
        "(b) => document.querySelectorAll('.figure .big').length === 4 && document.querySelector('.figure .big').innerText !== b",
        arg=before,
    )
    assert page.locator(".figure .big").count() == 4


def test_risk_row_opens_supplier_panel(page):
    page.goto(BASE + "/risk", wait_until="networkidle")
    page.wait_for_selector(".ag-row")
    page.locator(".ag-row").first.locator(".ag-cell").first.click()
    page.wait_for_selector(".side-panel")
    assert "risk score" in page.locator(".side-panel").inner_text()


def test_reports_search_and_open(page):
    page.goto(BASE + "/reports", wait_until="networkidle")
    page.locator('button.row-link, :text("No reports yet")').first.wait_for()
    if page.locator("button.row-link").count():
        page.locator("button.row-link").first.click()
        assert page.locator(".nicegui-markdown").count() >= 1
    page.get_by_label("Search past reports").fill("stockouts")
    page.get_by_role("button", name="Search").click()


def test_theme_toggle_switches_and_persists(page):
    page.goto(BASE + "/", wait_until="networkidle")
    toggle = page.get_by_label("Switch between light and dark theme")
    toggle.click()
    page.wait_for_selector("body.body--dark")
    page.reload(wait_until="networkidle")
    assert page.locator("body.body--dark").count() == 1


def test_about_dialog_opens(page):
    page.goto(BASE + "/", wait_until="networkidle")
    page.get_by_label("About this project").click()
    page.wait_for_selector("text=Tech stack")

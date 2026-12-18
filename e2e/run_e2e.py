"""End-to-end check in a real browser (Playwright). Needs the backend on :8000 and the frontend on :5173.

    pip install playwright && playwright install chromium
    python e2e/run_e2e.py          # writes screenshots to docs/screenshots
"""
import re
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:5173"
SHOTS = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
EMAIL = f"ann-{uuid.uuid4().hex[:6]}@example.com"
steps = []
T = date.today()


def ok(msg):
    steps.append(msg)
    print("ok  ", msg)


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)


    def cell(d):
        """Grid cell of a date in the month that is currently shown (Monday-first grid)."""
        return page.locator(".cell").nth(d.replace(day=1).weekday() + d.day - 1)

    def open_day(d, multi=False):
        diff = (d.year - T.year) * 12 + d.month - T.month
        for _ in range(abs(diff)):
            page.get_by_role("button", name="Next month" if diff > 0 else "Previous month").click()
        cell(d).click()

    def back_to_today():
        page.get_by_role("button", name="Today", exact=True).click()

    def same_month(offset):
        d = T + timedelta(days=offset)
        return d if d.month == T.month else T - timedelta(days=offset)

    # ---- registration with validation ----
    page.goto(f"{BASE}/register")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_text("Enter your name.")).to_be_visible()
    expect(page.get_by_text("Enter your date of birth.")).to_be_visible()
    ok("registration shows validation errors")
    page.fill("input[autocomplete=given-name]", "Ann")
    page.fill("input[type=email]", EMAIL)
    page.fill("input[type=password]", "password123")
    page.fill("input[type=date]", "2999-01-01")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_text("The date of birth must be in the past.")).to_be_visible()
    ok("future birth date is rejected")
    page.fill("input[type=date]", "1995-03-25")
    page.select_option("select", "LT")
    for topic in ("World", "Technology", "Science"):
        page.get_by_role("button", name=topic, exact=True).click()
    page.screenshot(path=str(SHOTS / "01-register.png"), full_page=True)
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("heading", name="Hello, Ann")).to_be_visible()
    ok("registered and landed on the dashboard")

    # ---- profile tile: age + zodiac ----
    expect(page.get_by_text("Aries")).to_be_visible()
    expect(page.get_by_text(" years old")).to_be_visible()
    ok("age and zodiac sign are shown")

    # ---- calendar: holidays of the chosen country ----
    expect(page.locator(".cell.hol").first).to_be_visible()
    ok("public holidays of Lithuania are highlighted")

    # ---- weekly event + delete one occurrence ----
    page.get_by_role("button", name="Add event").click()
    page.fill("input[maxlength='200']", "Gym")
    page.locator(".modal select").select_option("weekly")
    page.get_by_role("button", name="Save").click()
    agenda = page.locator(".agenda")
    expect(agenda.get_by_text("Gym")).to_be_visible()
    expect(agenda.get_by_text("Repeats")).to_be_visible()
    ok("weekly event created")
    agenda.get_by_role("button", name="Delete: Gym").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("Only this day")).to_be_visible()
    expect(dialog.get_by_text("This and all following days")).to_be_visible()
    expect(dialog.get_by_text("The whole series")).to_be_visible()
    page.screenshot(path=str(SHOTS / "02-delete-recurring.png"))
    dialog.get_by_role("button", name="Delete", exact=True).click()
    expect(agenda.get_by_text("Nothing planned for this day.")).to_be_visible()
    ok("deleting one occurrence leaves the rest of the series")
    open_day(T + timedelta(days=7))  # same weekday next week
    expect(agenda.get_by_text("Gym")).to_be_visible()
    back_to_today()
    ok("next week's occurrence still exists")

    # ---- multi-date selection ----
    page.get_by_role("button", name="Select several days").click()
    d1, d2 = sorted({same_month(2), same_month(3)})
    cell(d1).click()
    cell(d2).click()
    expect(page.get_by_text("2 days selected")).to_be_visible()
    page.get_by_role("button", name="Add event to these days").click()
    expect(page.get_by_text("The event will be created on 2 selected days.")).to_be_visible()
    expect(page.get_by_text("Repeating is available when one day is selected.")).to_be_visible()
    page.fill("input[maxlength='200']", "Dentist")
    page.get_by_role("button", name="Save").click()
    expect(cell(d1).locator(".dots i")).to_have_count(1)
    expect(cell(d2).locator(".dots i")).to_have_count(1)
    ok("one event created on several selected days")

    # ---- habits are tied to the selected day ----
    page.locator(".cell.today").click()
    page.get_by_placeholder("New habit", exact=False).fill("Read 20 minutes")
    page.locator(".habits form").get_by_role("button", name="Add").click()
    box = page.locator(".habits [role=checkbox]").first
    expect(box).to_have_attribute("aria-checked", "false")
    box.click()
    expect(box).to_have_attribute("aria-checked", "true")
    ok("habit marked for the selected day")
    cell(same_month(1)).click()  # another day of this month
    expect(page.locator(".habits [role=checkbox]").first).to_have_attribute("aria-checked", "false")
    ok("another day shows its own (empty) mark")
    page.locator(".cell.today").click()
    expect(page.locator(".habits [role=checkbox]").first).to_have_attribute("aria-checked", "true")
    open_day(T + timedelta(days=1))
    expect(page.locator(".habits")).to_contain_text("has not happened yet")
    expect(page.locator(".habits [role=checkbox]").first).to_be_disabled()
    ok("future days cannot be marked")
    back_to_today()

    # ---- entertainment: horoscope, tarot (once per day), dice ----
    fun = page.locator(".tile.fun")
    expect(fun.get_by_text("For entertainment only", exact=False).first).to_be_visible()
    expect(fun.get_by_text("Horoscope")).to_be_visible()
    expect(fun.get_by_text("Mindset for the day")).to_be_visible()
    ok("horoscope and daily mindset are shown and labelled as entertainment")
    fun.locator(".card").nth(2).click()
    expect(fun.locator(".result")).to_be_visible()
    first_card = fun.locator(".result strong").inner_text()
    expect(fun.locator(".card").nth(4)).to_be_disabled()
    page.reload()
    expect(fun.locator(".result strong")).to_have_text(first_card)
    ok("tarot: one card per day, same card after reload")
    fun.get_by_role("button", name="Roll", exact=True).click()
    expect(fun.locator(".die")).not_to_have_text("?")
    expect(fun.locator(".die")).not_to_have_text("–")
    ok("dice rolled")

    # ---- news + adaptation ----
    expect(page.locator(".feed li").first).to_be_visible()
    expect(page.get_by_text("Demo mode")).to_be_visible()
    items = page.locator(".feed li")
    n_before = items.count()
    expect(items.first.locator(".badge.demo")).to_be_visible()
    items.first.get_by_role("button", name="Why this?").click()
    expect(page.locator(".why").first).to_contain_text("Score")
    page.screenshot(path=str(SHOTS / "03-news-why.png"))
    first_title = items.first.locator(".headline").inner_text()
    items.first.get_by_role("button", name="Not interesting").click()
    expect(page.locator(".feed li .headline").filter(has_text=first_title)).to_have_count(0)
    ok("'Not interesting' hides the story")
    page.locator(".feed li").first.locator("button", has_text=re.compile(r"^\W*Interesting$")).click()
    expect(page.locator(".adapt .log li").first).to_be_visible()
    ok("adaptation log shows the signals")
    page.get_by_role("button", name="Rules and parameters").click()
    expect(page.get_by_text("Score = interest weight")).to_be_visible()
    # change interests -> the selection is recomputed
    page.get_by_role("button", name="Interests & profile").click()
    modal = page.get_by_role("dialog")
    expect(modal.get_by_placeholder("t.me/channel_name or @channel_name")).to_be_visible()
    modal.get_by_placeholder("t.me/channel_name or @channel_name").fill("https://t.me/gigabyteru")
    modal.locator("form").get_by_role("button", name="Add").click()
    expect(modal.get_by_text("@gigabyteru")).to_be_visible()
    ok("Telegram channel added from a t.me link")
    modal.get_by_placeholder("t.me/channel_name or @channel_name").fill("https://t.me/+AbCdEfGhIj")
    modal.locator("form").get_by_role("button", name="Add").click()
    expect(modal.get_by_text("Invite links do not work.")).to_be_visible()
    ok("invite links are rejected with a clear message")
    modal.get_by_role("button", name="World", exact=True).click()
    modal.get_by_role("button", name="Save").click()
    expect(page.locator(".feed .badge:not(.demo)").filter(has_text="World")).to_have_count(0)
    ok("changing interests recomputes the news")
    page.screenshot(path=str(SHOTS / "04-dashboard-en.png"), full_page=True)

    # ---- reset adaptation ----
    page.locator(".adapt").get_by_role("button", name="Reset adaptation").click()
    page.get_by_role("dialog").get_by_role("button", name="Reset adaptation").click()
    expect(page.get_by_text("Adaptation was reset")).to_be_visible()
    expect(page.get_by_text("No signals yet")).to_be_visible()
    ok("adaptation reset")

    # ---- persistence ----
    page.reload()
    expect(page.get_by_text("Read 20 minutes")).to_be_visible()
    expect(page.locator(".habits [role=checkbox]").first).to_have_attribute("aria-checked", "true")
    ok("habits and marks survive a reload")

    # ---- Russian ----
    page.get_by_role("button", name="RU", exact=True).click()
    expect(page.get_by_role("heading", name="Здравствуйте, Ann")).to_be_visible()
    expect(page.get_by_text("Овен")).to_be_visible()
    expect(page.locator(".tile.fun").get_by_text("Только для развлечения").first).to_be_visible()
    page.locator(".cell.hol").first.wait_for()
    page.wait_for_timeout(600)
    page.screenshot(path=str(SHOTS / "05-dashboard-ru.png"), full_page=True)
    ok("Russian interface")
    page.reload()
    expect(page.get_by_role("heading", name="Здравствуйте, Ann")).to_be_visible()
    ok("language is saved in the profile")

    # ---- mobile ----
    m = browser.new_page(viewport={"width": 390, "height": 844}, locale="en-GB")
    m.goto(BASE + "/login")
    m.fill("input[type=email]", EMAIL)
    m.fill("input[type=password]", "password123")
    m.get_by_role("button", name="Log in").click()
    m.get_by_role("heading", name="Здравствуйте, Ann").wait_for()  # the profile language (RU) is applied after login
    m.get_by_role("button", name="EN", exact=True).click()
    m.get_by_role("heading", name="Hello, Ann").wait_for()
    m.wait_for_timeout(800)
    width = m.evaluate("document.documentElement.scrollWidth")
    assert width <= 392, f"horizontal overflow on mobile: {width}px"
    m.screenshot(path=str(SHOTS / "06-dashboard-mobile.png"), full_page=True)
    ok("narrow screen has no horizontal scroll")

    browser.close()
    real = [e for e in errors if "Failed to load resource" not in e]
    assert not real, real
    ok("no console errors")
print(f"\n{len(steps)} checks passed")

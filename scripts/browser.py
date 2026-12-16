"""Run against the two local services. Requires optional Playwright and Chrome."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

folder = Path("artifacts/screens")
folder.mkdir(exist_ok=True, parents=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROME", "/usr/bin/google-chrome"), headless=True
    )
    p = browser.new_page(viewport={"width": 1440, "height": 1000})
    p.set_default_timeout(15000)
    p.goto("http://127.0.0.1:8571")

    def capture(name, expected):
        p.get_by_text(expected, exact=False).first.wait_for()
        p.wait_for_timeout(900)
        body = p.locator("body").inner_text()
        assert not p.locator("[data-testid=stException]").count(), body[-800:]
        print(name, expected, flush=True)
        p.screenshot(path=str(folder / (name + ".png")), full_page=True)

    def nav(i):
        p.locator("[role=radiogroup] label").nth(i).click()
        p.wait_for_timeout(600)

    def click(name):
        p.get_by_role("button", name=name, exact=True).first.click()

    capture("home", "研究 AAPL")
    nav(1)
    click("生成报告")
    capture("report", "已核验来源与计算")
    p.locator("[data-testid=stMain]").evaluate("el => el.scrollTo(0,el.scrollHeight)")
    p.wait_for_timeout(400)
    p.screenshot(path=str(folder / "report_detail.png"))
    nav(6)
    capture("trace", "结构化计划")
    nav(2)
    click("筛选")
    capture("screen", "符合条件的公司为 AAPL")
    nav(3)
    click("查看披露")
    capture("news", "待验证")
    nav(4)
    click("查找证据")
    capture("rag", "D3")
    nav(5)
    capture("history", "保存偏好")
    nav(7)
    capture("evaluation", "任务通过率")
    browser.close()

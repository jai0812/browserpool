"""Draw the link-preview picture from the built home page, using the installed Chrome."""

from playwright.sync_api import sync_playwright

from scripts.website.build import OUTPUT, SITE

SURGE_JUST_OVER = 22


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 630}, reduced_motion="reduce")
        page.route(
            "http://site/**",
            lambda route: route.fulfill(
                path=OUTPUT
                / (route.request.url.split("http://site/")[1].split("?")[0] or "index.html")
            ),
        )
        page.goto("http://site/")
        page.evaluate("document.fonts.ready")
        page.locator("#seek").fill(str(SURGE_JUST_OVER))
        page.add_style_tag(
            content=".bar,.pitch>div,.poolhead,.controls{display:none!important}"
            ".hero{padding:56px 0;height:630px}"
        )
        page.evaluate("scrollTo(0, 0)")
        page.wait_for_timeout(500)
        page.screenshot(path=SITE / "share.png")
        browser.close()


if __name__ == "__main__":
    main()

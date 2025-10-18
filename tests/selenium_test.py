# tests/selenium_test.py
import os, re, pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")
BROWSER = os.getenv("BROWSER", "").lower()  # optional override

def _make_driver():
    # Try an explicit choice first
    if BROWSER == "edge":
        from selenium.webdriver import Edge, EdgeOptions
        opts = EdgeOptions(); opts.add_argument("--headless=new"); opts.add_argument("--window-size=1280,900")
        return Edge(options=opts)
    if BROWSER == "firefox":
        from selenium.webdriver import Firefox, FirefoxOptions
        opts = FirefoxOptions(); opts.add_argument("-headless"); opts.add_argument("--width=1280"); opts.add_argument("--height=900")
        return Firefox(options=opts)
    if BROWSER == "chrome":
        from selenium.webdriver import Chrome
        from selenium.webdriver.chrome.options import Options
        opts = Options(); opts.add_argument("--headless=new"); opts.add_argument("--window-size=1280,900")
        return Chrome(options=opts)

    # Auto-detect: Edge → Firefox → Chrome
    try:
        from selenium.webdriver import Edge, EdgeOptions
        opts = EdgeOptions(); opts.add_argument("--headless=new"); opts.add_argument("--window-size=1280,900")
        return Edge(options=opts)
    except Exception:
        try:
            from selenium.webdriver import Firefox, FirefoxOptions
            opts = FirefoxOptions(); opts.add_argument("-headless"); opts.add_argument("--width=1280"); opts.add_argument("--height=900")
            return Firefox(options=opts)
        except Exception:
            from selenium.webdriver import Chrome
            from selenium.webdriver.chrome.options import Options
            opts = Options(); opts.add_argument("--headless=new"); opts.add_argument("--window-size=1280,900")
            return Chrome(options=opts)

@pytest.fixture(scope="session")
def driver():
    d = _make_driver()
    yield d
    d.quit()

def wait_css(d, sel, t=10):
    return WebDriverWait(d, t).until(EC.presence_of_element_located((By.CSS_SELECTOR, sel)))

def table_rows(d):
    return len(d.find_elements(By.CSS_SELECTOR, "table tbody tr"))

def total_from_page(d):
    txt = d.find_element(By.CSS_SELECTOR, "p").text
    m = re.search(r"(\d+)\s+results", txt)
    return int(m.group(1)) if m else None

def test_search_positive_returns_rows(driver):
    driver.get(f"{BASE_URL}/search")
    wait_css(driver, "table")
    assert table_rows(driver) > 0

def test_search_negative_zero_results(driver):
    driver.get(f"{BASE_URL}/search?start=2023-02-01&end=2023-02-02")
    wait_css(driver, "table")
    assert table_rows(driver) == 0
    assert total_from_page(driver) == 0

def test_aggregate_page_loads(driver):
    driver.get(f"{BASE_URL}/aggregate")
    wait_css(driver, "h1")
    assert "Complaints per Borough" in driver.find_element(By.TAG_NAME, "h1").text
    wait_css(driver, "table")
    assert table_rows(driver) >= 1

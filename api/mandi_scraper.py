import re
import ssl
from datetime import date, datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

import certifi


MARKET_SOURCES = {
    "neemuch": {
        "name": "Neemuch",
        "source_url": "https://dailymandibhav.net/neemuch-mandi-bhav/",
    },
    "mandsaur": {
        "name": "Mandsaur",
        "source_url": "https://dailymandibhav.net/mandsaur-mandi-bhav/",
    },
}
ALLOWED_HOSTS = {"dailymandibhav.net", "www.dailymandibhav.net"}
CHART_FILENAME_DATE = re.compile(
    r"IMG-(?P<compact>\d{8})|Screenshot_(?P<iso>\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)


class ChartImageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.image_urls = []

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return

        attributes = dict(attrs)
        for name in ("src", "data-src"):
            source = attributes.get(name)
            if source:
                self.image_urls.append(source)

        for candidate in attributes.get("srcset", "").split(","):
            source = candidate.strip().split(" ", 1)[0]
            if source:
                self.image_urls.append(source)


def _request_bytes(url, timeout):
    request = Request(url, headers={"User-Agent": "DailyUpdateMandiRates/1.0"})
    tls_context = ssl.create_default_context(cafile=certifi.where())
    with urlopen(request, timeout=timeout, context=tls_context) as response:
        return response.read()


def _dated_chart_candidates(page_html, source_url, market_name="Mandi"):
    parser = ChartImageParser()
    parser.feed(page_html)
    candidates = []

    for image_url in parser.image_urls:
        absolute_url = urljoin(source_url, image_url)
        parsed_url = urlparse(absolute_url)
        if parsed_url.scheme != "https" or parsed_url.hostname not in ALLOWED_HOSTS:
            continue
        if "/wp-content/uploads/" not in parsed_url.path:
            continue

        match = CHART_FILENAME_DATE.search(parsed_url.path)
        if not match:
            continue
        date_text = match.group("compact") or match.group("iso")
        date_format = "%Y%m%d" if match.group("compact") else "%Y-%m-%d"
        try:
            image_date = datetime.strptime(date_text, date_format).date()
        except ValueError:
            continue
        candidates.append((image_date, absolute_url))

    if not candidates:
        raise ValueError(f"{market_name} page has no dated mandi chart image")
    return max(candidates)


def fetch_market_chart(market, timeout=30):
    source = MARKET_SOURCES.get(market)
    if source is None:
        raise ValueError("Unsupported mandi market")

    source_url = source["source_url"]
    source_host = urlparse(source_url).hostname
    if source_host not in ALLOWED_HOSTS:
        raise ValueError("Mandi source must be a Daily Mandi Bhav market page")

    page_html = _request_bytes(source_url, timeout).decode("utf-8", errors="replace")
    chart_date, image_url = _dated_chart_candidates(page_html, source_url, source["name"])
    image_bytes = _request_bytes(image_url, timeout)
    if not image_bytes:
        raise ValueError(f"{source['name']} chart image was empty")
    return image_bytes, chart_date


def fetch_neemuch_chart(timeout=30):
    return fetch_market_chart("neemuch", timeout)


def fetch_mandsaur_chart(timeout=30):
    return fetch_market_chart("mandsaur", timeout)


def validate_chart_date(chart_date, max_age_days=7, today=None):
    if not isinstance(chart_date, date):
        raise ValueError("Mandi chart date is missing or invalid")
    today = today or date.today()
    age = (today - chart_date).days
    if age < 0:
        raise ValueError("Mandi chart is dated in the future")
    if max_age_days > 0 and age > max_age_days:
        raise ValueError(f"Mandi chart is stale ({age} days old)")
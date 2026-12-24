import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


refresh_url = os.environ.get("MANDI_REFRESH_URL", "").strip()
if not refresh_url:
    raise SystemExit("MANDI_REFRESH_URL must be configured")

request = Request(refresh_url, method="GET")

try:
    with urlopen(request, timeout=300) as response:
        print(response.read().decode("utf-8"))
except HTTPError as error:
    print(f"Mandi refresh failed with HTTP {error.code}: {error.read().decode('utf-8')}", file=sys.stderr)
    raise SystemExit(1) from error
except URLError as error:
    print(f"Could not reach the mandi refresh endpoint: {error.reason}", file=sys.stderr)
    raise SystemExit(1) from error

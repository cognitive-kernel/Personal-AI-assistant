# Pinned HTTP Transport

A standalone, standard-library-only Python package that makes `urllib` connect to a caller-approved IP address while preserving the original hostname for HTTPS certificate and SNI verification.

## Install

```bash
python -m pip install .
```

## Use

```python
import urllib.request
from pinned_http_transport import PinnedHTTPHandler, PinnedHTTPSHandler

# Implement this in the consuming application. Validate the URL scheme, hostname,
# port, all DNS answers and redirect policy before returning one approved IP.
def resolve_and_validate(url: str) -> str:
    ...

opener = urllib.request.build_opener(
    PinnedHTTPHandler(resolve_and_validate),
    PinnedHTTPSHandler(resolve_and_validate),
)
response = opener.open("https://example.org/", timeout=5)
try:
    body = response.read(1_000_000)
finally:
    response.close()
```

## Security boundary

This package is deliberately a transport primitive, not a complete SSRF defense. The resolver is responsible for rejecting unsafe schemes, credentials, disallowed ports/hosts, private or special-use addresses, mixed public/private DNS answers and unsafe redirect targets. The resolver is called for each request URL passed to the handler. The consuming application must also bound response size and timeouts and define redirect policy. HTTPS uses the original request hostname for TLS verification; certificate validation is not disabled.

## Validate

```bash
python -m pip install '.[test]'
python -m pytest -q tests
python -m pip install build
python -m build --wheel
```

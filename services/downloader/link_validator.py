import ipaddress
import re
from urllib.parse import urlsplit

class LinkValidationError(ValueError):
    pass

def validate_video_url(url: str) -> str:
    """
    Perform initial URL safety checks.
    This does not bypass login, private-content, or platform restrictions.
    """
    if not isinstance(url, str):
        raise LinkValidationError("A valid URL is required.")

    url = url.strip()
    if not url or len(url) > 4096:
        raise LinkValidationError("URL is empty or too long.")

    if any(ord(ch) < 32 for ch in url):
        raise LinkValidationError("URL contains invalid control characters.")

    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise LinkValidationError("Malformed URL.") from exc

    if parsed.scheme.lower() not in ("http", "https"):
        raise LinkValidationError("Only HTTP and HTTPS links are allowed.")

    if not host or not re.fullmatch(r"[a-zA-Z0-9.-]+", host):
        raise LinkValidationError("Invalid URL hostname.")

    if parsed.username is not None or parsed.password is not None:
        raise LinkValidationError("URLs containing embedded credentials are blocked.")

    if port not in (None, 80, 443):
        raise LinkValidationError("Non-standard URL ports are blocked.")

    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise LinkValidationError("Local network addresses are blocked.")

    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None

    if address is not None and (
        address.is_private or address.is_loopback or address.is_link_local
        or address.is_reserved or address.is_multicast or address.is_unspecified
    ):
        raise LinkValidationError("Private or reserved IP addresses are blocked.")

    return url

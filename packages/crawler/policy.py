"""Pure URL policy shared by submission, links, redirects and browser requests."""

import ipaddress
import re
from urllib.parse import quote, unquote, urljoin, urlsplit

import idna


class Denied(Exception):
    """Safe reason codes only. Never stringify networking or parsing exceptions."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def public_ip(value: str) -> str:
    addr = ipaddress.ip_address(value)
    if (
        not addr.is_global
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_unspecified
        or (
            isinstance(addr, ipaddress.IPv6Address)
            and (
                addr.ipv4_mapped
                or addr.sixtofour
                or addr.teredo
                or addr.is_site_local
                or not addr in ipaddress.IPv6Network("2000::/3")
            )
        )
        or str(addr) in {"168.63.129.16", "192.0.0.9", "192.0.0.10"}
    ):
        raise Denied("destination")
    return str(addr)


def hostname(value: str) -> str:
    if not value or "%" in value:
        raise Denied("destination")
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        host = (
            idna.encode(value.rstrip("."), uts46=True, std3_rules=True).decode().lower()
        )
        if (
            "." not in host
            or host.endswith(
                (
                    ".localhost",
                    ".internal",
                    ".local",
                    ".lan",
                    ".home",
                    ".arpa",
                    ".onion",
                )
            )
            or re.fullmatch(r"(0x[\da-f]+|\d+)", host.rsplit(".", 1)[1])
        ):
            raise Denied("destination")
        return host
    ip = public_ip(str(addr))
    return f"[{ip}]" if addr.version == 6 else ip


SENSITIVE = re.compile(
    r"(?i)(password|passwd|secret|token|signature|api[-_]?key|session|auth|credential|reset[-_]?password|invite|[a-z0-9_-]{40,})"
)
UNRESERVED = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~"


def normalize_escapes(path: str) -> str:
    """Normalize percent escapes without changing reserved octets."""

    def normalized(m: re.Match[str]) -> str:
        char = chr(int(m[1], 16))
        return char if char in UNRESERVED else m[0].upper()

    return re.sub(r"%([a-fA-F0-9]{2})", normalized, path)


def canonical(value: str, base: str = "") -> str:
    try:
        if not value or len(value) > 2048 or re.search(r"[\x00-\x20\x7f\\]", value):
            raise Denied("invalid_url")
        parsed = urlsplit(urljoin(base, value) if base else value)
        if parsed.scheme not in ("http", "https") or "@" in parsed.netloc:
            raise Denied("invalid_url")
        if parsed.port not in (None, 80 if parsed.scheme == "http" else 443):
            raise Denied("port")
        host = hostname(parsed.hostname or "")
        # Query strings are outside this anonymous sample. They can carry secrets
        # under arbitrary names. Reject them instead of silently auditing a new URL.
        raw = parsed.path or "/"
        decoded = unquote(raw, errors="strict")
        if parsed.query or SENSITIVE.search(decoded) or "@" in decoded:
            raise Denied("sensitive")
        if (
            re.search(r"[\x00-\x1f\x7f\\%]", decoded)
            or re.search(r"(?i)%2f", raw)
            or ".." in decoded.split("/")
        ):
            raise Denied("invalid_url")
        path = normalize_escapes(quote(raw, safe="/:@!$&'()*+,;=-._~%"))
        path = re.sub(r"/\.(?=/|$)", "", path) or "/"
        url = f"{parsed.scheme}://{host}{path}"
        if len(url) > 2048:
            raise Denied("invalid_url")
        return url
    except (UnicodeError, ValueError) as exc:
        raise Denied("invalid_url") from exc


def origin(url: str) -> str:
    parsed = urlsplit(url)
    return f"{parsed.scheme}://{parsed.netloc}"

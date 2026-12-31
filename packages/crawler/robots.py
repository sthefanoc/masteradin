"""Match groups and longest applicable path as in RFC 9309. Ambiguity fails closed."""

from urllib.parse import quote, urlsplit

from packages.crawler.policy import Denied, normalize_escapes


def parse(data: bytes) -> dict[str, list[tuple[str, bool]]]:
    groups: dict[str, list[tuple[str, bool]]] = {}
    agents: list[str] = []
    rules = False
    entries = 0
    if len(data) > 512 * 1024:
        raise Denied("robots_unavailable")
    for line in data.decode("utf-8-sig").splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()
        if not sep or len(line) > 4096:
            raise Denied("robots_unavailable")
        if key == "user-agent":
            if not value:
                raise Denied("robots_unavailable")
            if rules:
                agents = []
                rules = False
            agents.append(value.lower().split("/")[0])
            if len(agents) > 128:
                raise Denied("robots_unavailable")
        elif key in ("allow", "disallow"):
            if not agents:
                raise Denied("robots_unavailable")
            rules = True
            entries += len(agents)
            if entries > 16384:
                raise Denied("robots_unavailable")
            for agent in agents:
                groups.setdefault(agent, [])
            if value:
                if not value.startswith(("/", "*")):
                    raise Denied("robots_unavailable")
                pattern = normalize_escapes(quote(value, safe="/:@!$&'()*+,;=-._~%?"))
                for agent in agents:
                    groups[agent].append((pattern, key == "allow"))
        elif key not in (
            "sitemap",
            "crawl-delay",
            "host",
            "clean-param",
            "request-rate",
        ):
            raise Denied("robots_unavailable")
    return groups


def matches(pattern: str, path: str) -> bool:
    """Use literal segment search. Untrusted patterns cannot inject regexes."""
    anchored = pattern.endswith("$")
    segments = pattern.removesuffix("$").split("*")
    first = segments.pop(0)
    if not path.startswith(first):
        return False
    cursor = len(first)
    if anchored:
        if not segments:
            return cursor == len(path)
        suffix = segments.pop()
        if not path.endswith(suffix):
            return False
        path = path[: len(path) - len(suffix)]
    for part in segments:
        pos = path.find(part, cursor)
        if pos < 0:
            return False
        cursor = pos + len(part)
    return cursor <= len(path)


def allowed(
    groups: dict[str, list[tuple[str, bool]]], url: str, agent: str = "Masteradin"
) -> bool:
    path = urlsplit(url).path
    rules = groups.get(agent.lower(), groups.get("*", []))
    return max(
        ((len(pattern), allow) for pattern, allow in rules if matches(pattern, path)),
        default=(0, True),
    )[1]

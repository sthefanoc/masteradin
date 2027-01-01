"""Run only on the broker's isolated fixture network. No live requests."""

import json

import httpx


def probe() -> None:
    with httpx.Client(timeout=45, trust_env=False) as client:

        def count(name: str) -> int:
            return int(client.get("http://origin:8000/probe").json().get(name, 0))

        allowed = count("allowed")
        denied = count("denied")
        response = client.post(
            "http://127.0.0.1:8000/crawl",
            json={"url": "http://fixture.example/probe.html"},
        )
        response.raise_for_status()
        page, done = [json.loads(line) for line in response.iter_lines()]
        result = page["page"]["render"]
        assert [d["device"] for d in result["devices"]] == ["mobile", "desktop"]
        assert all(
            "script executed" in d["text"] and d["axe"] is not None
            for d in result["devices"]
        )
        assert result["lab"] and result["lab"]["fcpMs"] is not None, result.get(
            "labStage"
        )
        assert result["lab"]["omitted"] > 0 and result["omitted"] > 0
        assert done["counts"]["robots_denied"] == 1
        assert done["counts"]["destination"] == 1
        assert done["counts"]["port"] == 1
        assert done["counts"]["browser_denied"] >= 1
        assert count("allowed") == allowed + 1
        assert count("denied") == denied == 0
        print("Browser probe passed. One approved script. Zero denied origin hits.")


if __name__ == "__main__":
    probe()

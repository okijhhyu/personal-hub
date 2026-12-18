"""Find working proxies in a public list and print the NEWS_PROXY line for backend/.env.

    python scripts/find_proxy.py                       # downloads the ProxyScrape list, tests it from THIS computer
    python scripts/find_proxy.py --file list.json      # or a saved list / any text with proxy URLs
    python scripts/find_proxy.py --write               # also puts the fastest one into backend/.env

A proxy that works for someone else may not work for you, so the test runs on your machine against the real target
(by default a public Telegram channel preview). Free public proxies are unreliable and can read or alter plain-HTTP
traffic: use them only for public news, never for logins or personal data, and expect to repeat this often.
Needs:  pip install "httpx[socks]"   (already in backend/requirements.txt)
"""
import argparse
import asyncio
import re
import sys
import time
from pathlib import Path

import httpx

LIST_URL = "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport&format=json"
PROXY_RE = re.compile(r"\b(?:https?|socks4|socks5)://\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}\b")
ENV_FILE = Path(__file__).resolve().parent.parent / "backend" / ".env"


def extract(text: str) -> list[str]:
    """Extract proxy URLs from ProxyScrape JSON or plain text."""
    import json

    found = []

    # First, try to parse JSON.
    try:
        data = json.loads(text)

        if isinstance(data, dict):
            items = data.get("proxies", [])
        elif isinstance(data, list):
            items = data
        else:
            items = []

        for item in items:
            if not isinstance(item, dict):
                continue

            proxy = item.get("proxy")

            if proxy:
                found.append(proxy)
                continue

            ip = item.get("ip")
            port = item.get("port")
            protocol = item.get("protocol")

            if ip and port and protocol:
                found.append(f"{protocol}://{ip}:{port}")

    except (json.JSONDecodeError, TypeError):
        pass

    # Fallback: extract URLs from plain text.
    found.extend(PROXY_RE.findall(text))

    return list(dict.fromkeys(found))


async def check(proxy: str, target: str, marker: str, timeout: float, gate: asyncio.Semaphore):
    async with gate:
        started = time.monotonic()
        try:
            async with httpx.AsyncClient(proxy=proxy, timeout=timeout, follow_redirects=True) as client:
                resp = await client.get(target, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200 and marker in resp.text:
                return proxy, time.monotonic() - started
        except Exception:
            pass
    return None


async def find(
    proxies: list[str],
    target: str,
    marker: str,
    timeout: float,
    workers: int,
):
    gate = asyncio.Semaphore(workers)
    tasks = [
        asyncio.create_task(check(p, target, marker, timeout, gate))
        for p in proxies
    ]

    results = []
    total = len(tasks)

    for completed, task in enumerate(asyncio.as_completed(tasks), 1):
        result = await task

        if result:
            results.append(result)
            print(
                f"[{completed}/{total}] Working: {result[0]} "
                f"({result[1]:.1f}s)",
                flush=True,
            )

        elif completed % 10 == 0 or completed == total:
            print(
                f"Progress: {completed}/{total}, "
                f"working: {len(results)}",
                flush=True,
            )

    return sorted(results, key=lambda r: r[1])


def write_env(proxy: str) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines() if ENV_FILE.exists() else []
    lines = [ln for ln in lines if not ln.startswith("NEWS_PROXY=")] + [f"NEWS_PROXY={proxy}"]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", help="read proxies from this file instead of downloading the list")
    ap.add_argument("--url", default=LIST_URL)
    ap.add_argument("--target", default="https://t.me/s/durov", help="page that must load through the proxy")
    ap.add_argument("--marker", default="tgme", help="text that must be present in that page")
    ap.add_argument("--timeout", type=float, default=4.0)
    ap.add_argument("--workers", type=int, default=30)
    ap.add_argument("--limit", type=int, default=30, help="test at most this many proxies")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--write", action="store_true", help="save the fastest working proxy to backend/.env")
    args = ap.parse_args()
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    else:
        try:
            text = httpx.get(args.url, timeout=20).text
        except Exception as exc:
            print(f"Could not download the list ({type(exc).__name__}). Save it from the browser and use --file.")
            return 2
            
    proxies = extract(text)[: args.limit]
    print(f"Extracted {len(proxies)} proxies")
    print(f"{len(proxies)} proxies to test against {args.target} ...")
    good = asyncio.run(find(proxies, args.target, args.marker, args.timeout, args.workers))
    if not good:
        print("No working proxy found. Try again later, or use your VPN client's local proxy (see README, NEWS_PROXY).")
        return 1
    for proxy, seconds in good[: args.top]:
        print(f"{seconds:5.1f}s  {proxy}")
    best = good[0][0]
    print(f"\nPut this in backend/.env and restart the backend:\nNEWS_PROXY={best}")
    if args.write:
        write_env(best)
        print(f"Saved to {ENV_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

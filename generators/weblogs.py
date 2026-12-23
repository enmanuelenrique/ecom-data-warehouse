"""Generate two deterministic Apache combined log arrivals for the B2B demo."""

import argparse
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from toptal_de.database import source_connection


# Synthetic /16 networks, in order AR, BR, US, CL, UY, MX, CO, PY.
NETWORKS = (10, 20, 30, 40, 50, 60, 70, 80)
AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1",
    "CatalogBot/1.0 (+https://example.test/bot)",
)
BOUNDARY = datetime(2026, 12, 1, tzinfo=timezone.utc)


def scenarios(rng, size, second):
    # Shuffle bounded blocks. Only the second half contains late arrivals.
    block = (["duplicate"] * 4 + ["malformed"] * 2 + ["anonymous"] * 10
             + ["invalid_time"] + ["unknown"] * 4 + ["late"] * (12 if second else 0))
    block.extend(["normal"] * (200 - len(block)))
    for offset in range(0, size, len(block)):
        rng.shuffle(block)
        yield from block[:size - offset]


def request_line(rng, users, kind, second):
    if kind == "malformed":
        return f"truncated request {rng.getrandbits(64):016x}"

    username = "-" if kind == "anonymous" else rng.choice(users)
    network = rng.choices(NETWORKS, weights=(35, 20, 12, 9, 7, 7, 6, 4))[0]
    ip = f"10.{network}.{rng.randrange(256)}.{rng.randint(1, 254)}"
    if kind == "invalid_time":
        stamp = "31/Feb/2026:12:00:00 +0000"
    else:
        december = second and kind != "late"
        start = BOUNDARY if december else BOUNDARY - timedelta(days=30)
        instant = start + timedelta(seconds=rng.randrange((22 if december else 30) * 86400))
        month = "Dec" if december else "Nov"
        stamp = f"{instant.day:02}/{month}/2026:{instant:%H:%M:%S} +0000"
    agent = "UnclassifiedClient/0.1" if kind == "unknown" else rng.choices(
        AGENTS, weights=(38, 17, 30, 12, 3)
    )[0]
    request = rng.choice(("GET /catalog", "GET /", "GET /orders", "POST /cart",
                          f"GET /products/{rng.randint(1, 1000)}"))
    status = rng.choices((200, 302, 404, 500), weights=(90, 6, 3, 1))[0]
    referrer = rng.choice(("-", "https://example.test/", "https://example.test/catalog"))
    return (f'{ip} - {username} [{stamp}] "{request} HTTP/1.1" '
            f'{status} {rng.randint(100, 65535)} "{referrer}" "{agent}"')


def generate(users, records, seed, output):
    rng = random.Random(seed)
    output.mkdir(parents=True, exist_ok=True)
    paths = [output / "001_initial.log", output / "002_incremental.log"]
    if any(path.exists() for path in paths):
        raise SystemExit("Arrival files already exist. Choose a fresh --output directory.")

    # Retain only a small sample of valid requests for within- and across-file replay.
    sample = []
    initial = (records + 1) // 2
    for index, (path, size) in enumerate(zip(paths, (initial, records - initial))):
        with path.open("x", encoding="utf-8") as stream:
            for kind in scenarios(rng, size, index == 1):
                if kind == "duplicate" and sample:
                    line = rng.choice(sample)
                else:
                    line = request_line(rng, users, kind, index == 1)
                    if kind == "normal" and len(sample) < 5000:
                        sample.append(line)
                stream.write(line + "\n")
        print(f"{path}: {size:,} rows")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=int, default=500_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("data/weblogs"))
    args = parser.parse_args()
    if args.records < 2:
        parser.error("Two arrivals require at least two records")
    with source_connection() as source:
        users = [row[0] for row in source.execute("""
            SELECT username FROM b2b.platform_users u
            JOIN b2b.companies c USING (company_id)
            WHERE u.is_active AND c.is_active ORDER BY username
        """)]
    if not users:
        parser.error("Generate active B2B platform users first")
    print(f"Eligible platform users: {len(users):,}")
    generate(users, args.records, args.seed, args.output)


if __name__ == "__main__":
    main()

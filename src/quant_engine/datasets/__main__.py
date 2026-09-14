"""Offline data CLI, separate from python -m quant_engine."""

import argparse
from dataclasses import replace
from datetime import date
from getpass import getpass
import json
import os

from .config import DatabaseConfig
from .export import export_snapshot
from .migrate import migrate
from .models import DailyBar
from .store import MarketStore


def demo_bars():
    # Synthetic dates and prices: deliberately not a validated US exchange calendar.
    values = [
        ("2024-01-02", 100, 102, 99, 101, 10000),
        ("2024-01-03", 103, 105, 102, 104, 12000),
        ("2024-01-04", 104, 107, 103, 106, 11000),
        ("2024-01-05", 107, 110, 106, 109, 15000),
        ("2024-01-08", 108, 109, 104, 105, 14000),
        ("2024-01-09", 104, 105, 100, 101, 13000),
        ("2024-01-10", 100, 102, 98, 99, 16000),
        ("2024-01-11", 100, 104, 99, 103, 13000),
        ("2024-01-12", 104, 108, 103, 107, 14500),
        ("2024-01-15", 108, 112, 107, 111, 17000),
    ]
    return [DailyBar(date.fromisoformat(row[0]), *row[1:]) for row in values]


def main():
    parser = argparse.ArgumentParser(description="PostgreSQL raw daily-data tools")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Read connection identity only")
    commands.add_parser("migrate", help="Apply versioned schema migrations")
    commands.add_parser("seed-demo", help="Insert synthetic DEMO data (safe to repeat)")
    tiingo = commands.add_parser("fetch-tiingo", help="Download and import one US ticker; reject corporate actions")
    tiingo.add_argument("--symbol", required=True)
    tiingo.add_argument("--start", type=date.fromisoformat, required=True)
    tiingo.add_argument("--end", type=date.fromisoformat, required=True)
    tiingo.add_argument("--archive-dir", default="market_data/raw/tiingo")
    export = commands.add_parser("export", help="Export a new CSV snapshot")
    export.add_argument("--vendor", required=True)
    export.add_argument("--exchange", required=True)
    export.add_argument("--symbols", nargs="+", required=True)
    export.add_argument("--start", type=date.fromisoformat, required=True)
    export.add_argument("--end", type=date.fromisoformat, required=True)
    export.add_argument("--output-dir", default="market_data/snapshots")
    args = parser.parse_args()
    try:
        config = DatabaseConfig.from_env()
        if config.password is None:
            config = replace(config, password=getpass("Database password: "))
        if args.command == "check":
            with config.connect() as conn:
                print(conn.execute(
                    "SELECT current_database(),current_user,inet_server_port(),current_setting('TimeZone')"
                ).fetchone())
        elif args.command == "migrate":
            print(json.dumps({"applied": migrate(config)}))
        elif args.command == "seed-demo":
            print(json.dumps(MarketStore(config).ingest(
                vendor="SYNTHETIC", exchange="SYNTH", ticker="DEMO",
                bars=demo_bars(), source_label="built-in DEMO v1",
            )))
        elif args.command == "fetch-tiingo":
            from .providers.tiingo import TiingoClient
            from .tiingo_pipeline import ingest_tiingo
            token = os.getenv("TIINGO_API_TOKEN") or getpass("Tiingo API token: ")
            # Verify the database connection before spending provider requests.
            with config.connect() as conn:
                conn.execute("SELECT version FROM market_data.schema_migrations LIMIT 1").fetchone()
            print(json.dumps(ingest_tiingo(
                TiingoClient(token), MarketStore(config), ticker=args.symbol,
                start=args.start, end=args.end, archive_root=args.archive_dir,
            )))
        else:
            print(export_snapshot(
                MarketStore(config), args.output_dir, vendor=args.vendor, exchange=args.exchange,
                tickers=args.symbols, start=args.start, end=args.end,
            ))
    except (ValueError, RuntimeError) as exc:
        # Application errors contain no connection credentials.
        parser.exit(1, f"Data command failed: {exc}\n")
    except Exception as exc:
        # Driver exceptions may contain connection details; never print them or a traceback.
        parser.exit(1, f"Data command failed ({type(exc).__name__}). "
                    "Check connection settings, migrations, and file permissions.\n")


if __name__ == "__main__":
    main()

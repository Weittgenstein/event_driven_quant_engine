"""Archive one bounded US economic data request. Secrets are read from the environment."""
import argparse
from datetime import date
from pathlib import Path

from quant_engine.datasets.providers.public import archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("market_data/economic"))
    providers = parser.add_subparsers(dest="provider", required=True)
    providers.add_parser("sec").add_argument("cik", type=int)
    fred = providers.add_parser("fred")
    fred.add_argument("series_id")
    for field in ("observation_start", "observation_end", "realtime_start", "realtime_end"):
        fred.add_argument(field, type=date.fromisoformat)
    args = vars(parser.parse_args())
    root, provider = args.pop("root"), args.pop("provider")
    if provider == "fred":
        if (args["observation_start"] > args["observation_end"]
                or args["realtime_start"] > args["realtime_end"]):
            parser.error("Reversed date range")
        args = {k: str(v) for k, v in args.items()}
    print(archive(root, provider, args))


if __name__ == "__main__":
    main()

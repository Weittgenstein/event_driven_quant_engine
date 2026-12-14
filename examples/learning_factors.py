"""Run or replay a bounded adaptive expression search without opening the test segment."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from quant_engine.experiments.archive import canonical
from quant_engine.learning.factor_search import factor_search
from quant_engine.research.demo import demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/learning_factors"))
    parser.add_argument("--replay", type=Path, help="Existing events.jsonl to verify")
    args = parser.parse_args()
    try:
        start = perf_counter()
        root = args.output_dir/uuid4().hex
        root.mkdir(parents=True)
        with TemporaryDirectory() as tmp:
            panel = demo(Path(tmp), periods=180, count=8, seed=2110)
            summary, tables = factor_search(panel, args.replay or root/"events.jsonl",
                                            data_seed=2110, replay=bool(args.replay))
        for key, table in tables.items():
            table.to_csv(root/(key+".csv"))
        summary.update(kind="synthetic", data_seed=2110, replay=bool(args.replay), seconds=perf_counter()-start)
        (root/"summary.json").write_text(canonical(summary), encoding="utf-8")
        print((root/"summary.json").resolve())
    except (ValueError, OSError, RuntimeError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

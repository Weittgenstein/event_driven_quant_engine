"""Pair uninterrupted and recovered, explicitly authorized paper missions on a local broker."""
import argparse
from itertools import islice
import json
from pathlib import Path
from uuid import uuid4

from quant_engine.accounts import sleeves
from quant_engine.experiments.archive import digest
from quant_engine.mission_store import MissionStore
from quant_engine.paper.broker import PaperBroker
from quant_engine.paper.feed import synthetic_stream
from quant_engine.paper.operations import Grant, stop
from quant_engine.paper_mission import resume_paper, start_paper
from quant_engine.portfolio_mission import Constant, PortfolioModel, threshold, volatilities


def _run(root, grant, seed, make, interrupt):
    mid = start_paper(root, make(), grant=grant, paper_orders=True)
    options = dict(paper_account=grant.account, paper_orders=True, process=True)
    if interrupt:
        lost = resume_paper(root, mid, make(), synthetic_stream(seed), lose_reply=True, **options)
        if lost["phase"] != "disconnected" or lost["unknown"] != "submit":
            stop(root, mid, paper_account=grant.account)
            raise ValueError(f"Expected unacknowledged submission in {mid}")
    # A fresh adapter reattaches. End at the third decision, leaving working orders.
    report = resume_paper(root, mid, make(), islice(synthetic_stream(seed), 42), **options)
    result = stop(root, mid, paper_account=grant.account, process=True)
    folder = MissionStore(root, mid).path
    broker = PaperBroker(folder/"paper.sqlite3", grant.account)
    final = broker.snapshot()
    if (report["phase"] != "waiting" or report["frame_count"] != 42 or report["steps"] != 3
            or result["halt_reason"] != "cancelled" or not final.stopped or result["working"]
            or not report["working"] or result["cancelled"] != len(report["working"])
            or result["submissions"] != len(final.orders) or result["recovered"] != int(interrupt)
            or report["duplicates"] != 22*int(interrupt) or not result["tokens_complete"]
            or json.loads((folder/"confirmed.json").read_text()) != final.model_dump(mode="json")
            or len({o.client_id for o in final.orders}) != len(final.orders)):
        raise ValueError(f"Paper reconciliation failed for {mid}")
    # An additional independent path uses the daily account, without a broker.
    choices = iter(report["choices"])
    reference = sleeves.replay(sleeves.synthetic(seed, periods=21), lambda ctx: next(choices))
    views = [e["view"] for line in (folder/"trace.jsonl").read_text().splitlines()
             if (e := json.loads(line))["kind"] == "observation"]
    contexts = [day.plan.context for day in reference.ledger if day.plan]
    matches = 0
    for view, ctx, choice in zip(views, contexts, result["choices"], strict=True):
        if (view["as_of"], view["cash_cents"], view["nav_cents"], tuple(view["vol_bps"])) != (
                ctx.day, ctx.cash, ctx.nav, volatilities(ctx)):
            raise ValueError(f"Paper observation disagrees for {mid}")
        matches += threshold(view["vol_bps"]) == choice
    expected = sleeves.metrics(reference)
    if (result["nav"] != expected["nav"] or result["fees"] != expected["fees"]
            or dict(reference.ledger[-1].net.positions) != result["positions"]):
        raise ValueError(f"Daily replay disagrees for {mid}")
    # Keys are scoped to one mission. Normalize only these IDs for cross-mission comparison.
    ids = {o.client_id: i for i, o in enumerate(final.orders)}
    economics = digest(dict(orders=[(o.frame_seq, o.symbol, o.signed) for o in final.orders],
                            updates=[dict(u.model_dump(), client_id=ids[u.client_id]) for u in final.updates],
                            nav=result["nav"], positions=result["positions"], cash=result["cash"], fees=result["fees"]))
    return dict(result, economics_sha256=economics, threshold_matches=matches)


def compare(root, account, *, seed=21401, model=None):
    grant = Grant(account=account, clock="replay")
    cases = {"constant": lambda: Constant("minimum")}
    if model is not None:
        cases["local"] = lambda: PortfolioModel(model)
    rows = {}
    for name, make in cases.items():
        clean, recovered = (_run(root, grant, seed, make, fault) for fault in (False, True))
        keys = ("choices", "tokens", "threshold_matches", "economics_sha256")
        match = all(clean[key] == recovered[key] for key in keys)
        rows[name] = dict(clean=clean, recovered=recovered, matched=match)
    path = root/"comparison.json"
    path.write_text(json.dumps(dict(kind="local paper, synthetic USD cents", seed=seed, cases=rows),
                               indent=2, allow_nan=False))
    return path, all(row["matched"] for row in rows.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-account", required=True, help="Authorize these local autonomous paper drills")
    parser.add_argument("--seed", type=int, default=21401)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/paper-missions"))
    parser.add_argument("--model", type=Path, help="Optional trusted SmolLM2 GGUF")
    args = parser.parse_args()
    path, ok = compare(args.output_dir/uuid4().hex, args.paper_account, seed=args.seed, model=args.model)
    print(path.resolve())
    raise SystemExit(0 if ok else 2)

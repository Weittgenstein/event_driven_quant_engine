"""Repeat held-out research tasks, optionally using the generated MCP SDK profiles."""
import argparse
from contextlib import contextmanager
from functools import partial
import json
import shutil

from quant_engine.agent_evaluation import evaluate
from quant_engine.lab import Receipt, synthetic_tools
from quant_engine.lab.profiles import CONFIGS, prepare
from quant_engine.qah import LocalModel
from quant_engine.research_mission import ResearchPolicy


@contextmanager
def profile(client, folder):
    from anyio.from_thread import start_blocking_portal
    from examples.lab_clients import sdk

    workspace = prepare(folder, client)
    tools = synthetic_tools(workspace.parent/"state", caller_id=client)
    with start_blocking_portal() as portal, portal.wrap_async_context_manager(sdk(workspace)) as (call, info):
        def send(request):
            args = dict(request)
            name = "lab_" + args.pop("operation")
            args.pop("version")
            error, data, text = portal.call(call, name, args)
            receipt = Receipt.model_validate(data)
            if data != json.loads(text) or error != (receipt.status == "error"):
                raise ValueError("Inconsistent MCP result")
            return receipt

        yield tools, send, {**info, "profile": client, "native_executable_found": bool(shutil.which(client)),
                            "native_inference": False}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model")
    cli.add_argument("--repetitions", type=int, default=2)
    cli.add_argument("--split", choices=("development", "held_out"), default="held_out")
    cli.add_argument("--profiles", action="store_true")
    args = cli.parse_args()
    planner = LocalModel(args.model) if args.model else ResearchPolicy()
    profiles = {f"sdk_{c}": partial(profile, c) for c in CONFIGS} if args.profiles else {}
    print(evaluate("outputs/agent_evaluation", planner, repetitions=args.repetitions,
                   split=args.split, transports=profiles))

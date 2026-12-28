"""Local inference only. No names, evidence or free-text records in prompts."""

import json
import time
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "qwen2.5:0.5b"
VERSION = "prep-v2"


def options(data):
    demand = data["sold"] + data["missing"]
    choices = {"demand": demand, "plan": data["plan"]}
    if "previous" in data:
        p = data["previous"]
        choices["mean"] = (demand + p["sold"] + p["missing"] + 1) // 2
    return choices


def predict(data):
    choices = options(data)
    prompt = (
        "Choose a preparation strategy. Minimize waste and unmet demand. "
        "Prefer demand unless the prior error supports smoothing or the operator plan. "
        "Previous error is prediction minus observed demand. Respond with the choice key in JSON.\n"
        + json.dumps({"observations": data, "choices": choices})
    )
    schema = {
        "type": "object",
        "properties": {"choice": {"type": "string", "enum": list(choices)}},
        "required": ["choice"],
    }
    body = dict(
        model=MODEL,
        prompt=prompt,
        stream=False,
        format=schema,
        options={"temperature": 0, "num_predict": 48},
    )
    req = Request(
        "http://127.0.0.1:11434/api/generate",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    start = time.monotonic()
    with build_opener(ProxyHandler({})).open(req, timeout=60) as response:
        result = json.load(response)
    choice = json.loads(result["response"])["choice"]
    if not result["done"] or choice not in choices:
        raise ValueError("invalid strategy")
    return dict(
        portions=choices[choice],
        strategy=choice,
        choices=choices,
        input=result.get("prompt_eval_count"),
        output=result.get("eval_count"),
        elapsed_ms=round((time.monotonic() - start) * 1000),
    )

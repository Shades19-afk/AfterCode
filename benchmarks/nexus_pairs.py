"""Fixed contract study. Run with python -m benchmarks.nexus_pairs."""

import asyncio
import json
import os
import tempfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from aftercode.nexus import NexusJob, Review, Rule
from aftercode.scout.models import Scenario, Step

# Labels are only used by the fixture server and scorer. Identical plans per pair.
PAGE = """<!doctype html><html lang="en"><title>Workshop inventory</title>
<h1>Workshop inventory</h1>
<button id="apply">Apply</button>
<output id="counter">1</output><output id="state">waiting</output>
<span id="units">3</span><span id="rate">5.25</span><span id="sum">0</span>
<table id="inventory"><tbody></tbody></table>
<script>
const fault = FAULT, mode = MODE, by = id=>document.getElementById(id);
const base=[['a','8'],['b','3'],['c','3']];
function rows(data){document.querySelector('tbody').replaceChildren(...data.map(values=>{
 const row=document.createElement('tr');
 for(const v of values)row.insertCell().textContent=v;
 return row;
}));}
rows(sessionStorage.saved?JSON.parse(sessionStorage.saved):base);
by('apply').onclick=async()=>{
 const updated=[['a','6'],...base.slice(1)];
 switch(mode){
 case 'count_delta':
 by('counter').textContent=fault?Number(by('counter').textContent)+1:2;
 by('apply').style.marginLeft='200px';break;
 case 'filter':rows(fault?[base[0],base[1]]:base.slice(1));break;
 case 'sort':rows(fault?base:[base[2],base[1],base[0]]);break;
 case 'update':rows(fault?base:updated);break;
 case 'persist':rows(updated);if(!fault)sessionStorage.saved=JSON.stringify(updated);break;
 case 'reset':rows(fault?[base[1],base[0],base[0]]:base);break;
 case 'create':rows([...base,[fault?'c':'d','2']]);break;
 case 'delete':rows(fault?base.slice(0,2):base.slice(1));break;
 case 'api_ui':{
  const data=await (await fetch('/inventory')).json();
  rows(fault?base:data.map(x=>[x.id,x.amount]));break;}
 case 'subtotal':by('sum').textContent=fault?'15.50':'15.75';break;
 }
 if(mode!=='eventually'||!fault)by('state').textContent='ready';
 const mark=document.createElement('div');mark.textContent='Processed';mark.dataset.testid='done';
 if(!document.querySelector('[data-testid=done]'))document.body.append(mark);
};
</script></html>"""


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/inventory":
            data = (
                b'[{"id":"a","amount":6},{"id":"b","amount":3},{"id":"c","amount":3}]'
            )
            mime = "application/json"
        elif self.path.rstrip("/").endswith(("/a", "/b")):
            mode, variant = self.path.strip("/").split("/")
            if mode not in CASES:
                return self.send_error(404)
            data = (
                PAGE.replace("MODE", json.dumps(mode))
                .replace("FAULT", json.dumps(broken(mode, variant)))
                .encode()
            )
            mime = "text/html"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


CASES = {
    "count_delta": {"target": "counter", "split_double": True},
    "filter": {"value": "3"},
    "sort": {},
    "update": {"record": "a", "value": "6"},
    "persist": {"record": "a", "baseline": 2},
    "reset": {},
    "create": {"record": "d"},
    "delete": {"record": "a"},
    "api_ui": {"endpoint": "/inventory", "field": "amount"},
    "subtotal": {"target": "sum", "quantity": "units", "unit_price": "rate"},
    "eventually": {"target": "state", "value": "ready", "deadline_ms": 400},
}


def broken(mode, variant):
    return (variant == "a") == (list(CASES).index(mode) % 2 == 0)


@contextmanager
def site():
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def review(base, mode, variant):
    steps = [
        Step(action="double" if mode == "count_delta" else "click", target="Apply"),
        Step(action="wait", by="testid", target="done"),
    ]
    if mode == "persist":
        steps.append(Step(action="refresh"))
    return Review(
        scenario=Scenario(
            name="Inventory", url=f"{base}/{mode}/{variant}", steps=steps
        ),
        approved=True,
        rule=Rule.model_validate({"check": mode, "target": "inventory", **CASES[mode]}),
    )


async def study(base):
    results = []
    for mode in CASES:
        for variant in ("a", "b"):
            job = NexusJob(review(base, mode, variant))
            result = await job.execute()
            correct = "failed" if broken(mode, variant) else "passed"
            verdict = result.status == correct and result.message.startswith("Nexus ")
            print(mode, variant, correct, result.status, result.message, flush=True)
            results.append((verdict, result.duration_ms))
    print(
        "Matched",
        sum(v for v, _ in results),
        "of",
        len(results),
        "time_ms",
        sum(t for _, t in results),
    )
    if not all(v for v, _ in results):
        raise SystemExit(1)


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as root,
        patch.dict(
            os.environ, AFTERCODE_DB=root + "/db", AFTERCODE_ARTIFACTS=root + "/media"
        ),
        site() as url,
    ):
        asyncio.run(study(url))

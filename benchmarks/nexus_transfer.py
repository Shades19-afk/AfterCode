"""Separate paired ticket application. Compare the same TESLA workflow with and without a rule."""

import argparse
import asyncio
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from aftercode.nexus import NexusJob, Review, Rule
from aftercode.tesla.runtime import Approval, Campaign, Selection, Settings

# Each route has one observable button and one developer expectation.
RULES = {
    "reserve": Rule(check="count_delta", target="seats", delta=-2),
    "estimate": Rule(
        check="subtotal", target="quote", quantity="tickets", unit_price="face"
    ),
    "zone": Rule(check="filter", target="hall", value="Balcony"),
    "arrange": Rule(check="sort", target="hall", direction="desc", kind="text"),
}
BROKEN = {"reserve": "y", "estimate": "x", "zone": "y", "arrange": "x"}


class Tickets(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        parts = self.path.strip("/").split("/")
        if len(parts) != 2 or parts[0] not in RULES or parts[1] not in ("x", "y"):
            return self.send_error(404)
        mode, label = parts
        fault = BROKEN[mode] == label
        change = {
            "reserve": "seats.textContent=" + ("6" if fault else "5"),
            "estimate": "quote.textContent=" + ("40" if fault else "42"),
            "zone": "hall.rows[" + ("0" if fault else "1") + "].remove()",
            "arrange": "hall.dataset.tried='true'"
            if fault
            else "hall.tBodies[0].append(hall.rows[0])",
        }[mode]
        page = f"""<!doctype html><title>Festival desk</title>
        <section><h1>Two tickets</h1>
        <p>Available <strong data-testid="seats" id="seats">7</strong></p>
        <p><span id="tickets">2</span> tickets at <span id="face">21</span>.
        Due <b id="quote">0</b></p>
        <table data-testid="hall" id="hall"><tbody><tr><td>L</td><td>Balcony</td></tr>
        <tr><td>R</td><td>Floor</td></tr></tbody></table>
        <button type="button">Continue</button><p id="feedback"></p>
        <script>document.querySelector('button').onclick=()=>{{{change};feedback.textContent='Done'}};</script></section>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(page.encode())


async def compare(base):
    for name, rule in RULES.items():
        for variant in ("x", "y"):
            plan = Campaign(
                Settings(url=f"{base}/{name}/{variant}", attempts=0, max_pages=1)
            )
            await plan.execute()
            cases = [c for c in plan.cases if c.kind == "observe" and not c.review]
            if len(cases) != 1:
                raise RuntimeError("Missing automatic proposal")
            approval = Approval(id=cases[0].id, disposable=True)
            plan.prepare(Selection(approved=[approval]))
            await plan.execute()
            auto = plan.results[approval.id]
            scenario = plan.resolve(approval).scenario
            result = await NexusJob(
                Review(scenario=scenario, rule=rule, approved=True)
            ).execute()
            print(
                name,
                variant,
                "broken" if BROKEN[name] == variant else "healthy",
                auto["classification"],
                auto["attempts"][0]["duration"],
                result.status,
                result.duration_ms,
                result.message,
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--serve", action="store_true", help="Serve the ticket demo on loopback"
    )
    if parser.parse_args().serve:
        with ThreadingHTTPServer(("127.0.0.1", 4195), Tickets) as demo:
            print("Ticket demo at http://127.0.0.1:4195/estimate/x")
            demo.serve_forever()
        raise SystemExit

    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.dict(
            os.environ, AFTERCODE_DB=tmp + "/db", AFTERCODE_ARTIFACTS=tmp + "/media"
        ),
        ThreadingHTTPServer(("127.0.0.1", 0), Tickets) as srv,
    ):
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            asyncio.run(compare(f"http://127.0.0.1:{srv.server_port}"))
        finally:
            srv.shutdown()
            t.join()

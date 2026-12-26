"""Developer-approved outcome checks layered on SCOUT's isolated execution."""

import asyncio
import json
import re
from time import monotonic
from typing import Literal, Self
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from playwright.async_api import Error, Page, Response
from pydantic import Field, ValidationError, model_validator

from .nexus_core import Result as Finding
from .nexus_core import match
from .scout.engine import Job
from .scout.models import Config, Definition, Result, Scenario, Step, Strict, origin
from .scout.routes import active, body, invalid, pool, run_worker

router = APIRouter(prefix="/api/nexus")
Check = Literal[
    "count_delta",
    "subtotal",
    "filter",
    "sort",
    "persist",
    "create",
    "update",
    "delete",
    "reset",
    "api_ui",
    "eventually",
]


class Rule(Strict):
    check: Check
    target: str = Field(min_length=1, max_length=100, pattern=r"^[\w.:-]+$")
    baseline: int = Field(default=0, ge=0, le=49)
    delta: int = Field(default=1, ge=-100000, le=100000)
    quantity: str = Field(default="", max_length=100, pattern=r"^[\w.:-]*$")
    unit_price: str = Field(default="", max_length=100, pattern=r"^[\w.:-]*$")
    tolerance: str = Field(default="0", pattern=r"^\d{1,6}(\.\d{1,6})?$")
    id_column: int = Field(default=1, ge=1, le=50)
    column: int = Field(default=2, ge=1, le=50)
    record: str = Field(default="", max_length=120)
    value: str = Field(default="", max_length=120)
    direction: Literal["asc", "desc"] = "asc"
    kind: Literal["number", "text"] = "number"
    endpoint: str = Field(default="", max_length=180, pattern=r"^(/[\w./-]*)?$")
    field: str = Field(default="", max_length=64, pattern=r"^[\w-]*$")
    deadline_ms: int = Field(default=2000, ge=200, le=10000)
    split_double: bool = False

    @model_validator(mode="after")
    def required(self) -> Self:
        if self.check == "subtotal" and not (self.quantity and self.unit_price):
            raise ValueError("Specify both operand element IDs")
        if self.check in {"create", "update", "persist", "delete"} and not self.record:
            raise ValueError("Supply a stable record ID")
        if self.check in {"eventually", "filter", "update"} and not self.value:
            raise ValueError("Expected text is required")
        if self.check == "api_ui" and not (self.endpoint and self.field):
            raise ValueError("Specify the observed request path and JSON field")
        return self


class Review(Definition):
    rule: Rule
    approved: bool

    @model_validator(mode="after")
    def validate_review(self) -> Self:
        if not self.approved:
            raise ValueError("Review and approve this workflow and its expectation")
        steps = self.scenario.steps
        if self.rule.baseline >= len(steps):
            raise ValueError("Before step must precede the end")
        if self.rule.check == "persist":
            rest = steps[self.rule.baseline :]
            if rest[0].action != "refresh" or any(s.action != "wait" for s in rest[1:]):
                raise ValueError(
                    "Capture immediately before refresh, followed only by optional waits"
                )
        return self


# Fixed DOM probe. All selectors are constants. Values cross into the browser as data.
PROBE = """({name,table,idcol,col})=>{
 const named=Array.from(document.querySelectorAll('[id],[data-testid]')).filter(
   el=>el.id===name||el.getAttribute('data-testid')===name);
 const visible=el=>el.getClientRects().length>0&&getComputedStyle(el).visibility==='visible';
 if(named.length!==1||!visible(named[0])) return null;
 const root=named[0];
 if(root.closest('[aria-busy="true"]')||root.querySelector('[aria-busy="true"]'))return null;
 if(!table){
   if(root.matches('input[type=number]'))return root.value;
   if(root.matches('input,textarea,select'))return null;
   const text=root.innerText?.trim();
   return text?.length<=160?text:null;
 }
 if(!(root instanceof HTMLTableElement)||!root.tBodies.length)return null;
 const rows=Array.from(root.tBodies).flatMap(body=>Array.from(body.rows)).filter(visible);
 if(rows.length>200)return null;
 const out=[];
 for(const row of rows){
  const cells=[row.cells[idcol-1],row.cells[col-1]];
  if(cells.some(el=>!el||!visible(el)||el.colSpan!==1||el.rowSpan!==1))return null;
  const [id,value]=cells.map(el=>el.innerText.trim());
  if(!id||id.length>120||value.length>160)return null;
  out.push({id,value});
 }
 return out;
}"""


class NexusJob(Job):
    def __init__(self, review: Review):
        r = self.rule = review.rule
        case = review.scenario
        steps: list[Step] = []
        self.before_index = 0
        for i, s in enumerate(case.steps):
            if i == r.baseline:
                self.before_index = len(steps)
            if s.action == "double" and r.split_double:
                steps.extend([s.model_copy(update={"action": "click"})] * 2)
            else:
                steps.append(s)
        scenario = Scenario(
            name=("Nexus · " + case.name)[:80], url=case.url, steps=steps
        )
        super().__init__(
            Config(
                url=case.url,
                scenario=scenario,
                viewport="desktop",
                project_id=review.project_id,
            )
        )
        self.before: object = None
        self.responses: list[Response] = []

    async def observe(self, page: Page) -> None:
        if self.rule.check == "api_ui":

            def observed(res: Response) -> None:
                if (
                    res.request.resource_type in ("xhr", "fetch")
                    and res.url.startswith(("http://", "https://"))
                    and origin(res.url) == origin(self.c.url)
                    and urlsplit(res.url).path == self.rule.endpoint
                    and len(self.responses) < 2
                ):
                    self.responses.append(res)

            page.on("response", observed)

    async def read(self, page: Page, name: str, table: bool = False):
        r = self.rule
        if origin(page.url) != origin(self.c.url):
            return None
        return await page.evaluate(
            PROBE, {"name": name, "table": table, "idcol": r.id_column, "col": r.column}
        )

    async def api_projection(self):
        if len(self.responses) != 1:
            return None
        res = self.responses[0]
        headers = res.headers
        size = int(headers.get("content-length", "0"))
        if (
            not res.ok
            or not 0 < size <= 65536
            or headers.get("content-encoding", "identity") != "identity"
            or headers.get("content-type", "").split(";")[0].strip()
            != "application/json"
        ):
            return None
        data = json.loads(await res.body())
        if not isinstance(data, list) or not 0 < len(data) <= 200:
            return None
        out = []
        for row in data:
            if not isinstance(row, dict):
                return None
            key = row.get("id")
            v = row.get(self.rule.field)
            if type(key) not in (int, str) or type(v) not in (int, str, float):
                return None
            out.append({"id": str(key), "value": str(v)})
        return out

    async def evaluate_rule(self, page: Page) -> Finding:
        r = self.rule

        def skip(reason: str) -> Finding:
            return Finding(r.check, "approved", "skip", reason)

        if r.check == "eventually":
            start = monotonic()
            seen = False
            while True:
                current = await self.read(page, r.target)
                elapsed = (monotonic() - start) * 1000
                if current is not None:
                    seen = True
                if current == r.value and elapsed <= r.deadline_ms:
                    return Finding(
                        r.check,
                        "approved",
                        "pass",
                        "Expected text observed by deadline",
                        r.deadline_ms,
                        round(elapsed),
                    )
                if elapsed >= r.deadline_ms:
                    if not seen or current is None or current == r.value:
                        return skip(
                            "Deadline observation ambiguous or target unavailable"
                        )
                    return Finding(
                        r.check,
                        "approved",
                        "fail",
                        "Expected text absent at deadline",
                        r.deadline_ms,
                        "not observed",
                    )
                await asyncio.sleep(min(0.05, (r.deadline_ms - elapsed) / 1000))
        data: dict = {}
        if r.check == "subtotal":
            values = [
                await self.read(page, key)
                for key in (r.quantity, r.unit_price, r.target)
            ]
            if any(v is None for v in values):
                return skip("A subtotal operand or result was unavailable")
            data.update(
                quantity=values[0],
                unit_price=values[1],
                subtotal=values[2],
                formula="quantity*unit_price",
                tolerance=r.tolerance,
            )
        elif r.check == "count_delta":
            final = await self.read(page, r.target)
            if not all(
                isinstance(x, str) and re.fullmatch("[0-9]{1,10}", x)
                for x in [self.before, final]
            ):
                return skip("Need two visible integer counters")
            data.update(before=int(str(self.before)), after=int(final), delta=r.delta)
        else:
            after = await self.read(page, r.target, True)
            before = await self.api_projection() if r.check == "api_ui" else self.before
            if before is None or after is None:
                return skip("Missing or ambiguous table or API observation")
            data.update(
                before=before,
                after=after,
                complete=True,
                field="value",
                value=r.value,
                expected=r.value,
                kind=r.kind,
                direction=r.direction,
                id=r.record,
                reloaded=r.check == "persist",
            )
        return match(r.check, data, "approved")

    async def capture(self, page: Page, row: Result, save: bool = False) -> None:
        """Run at the SCOUT step boundary, before aggregation and persistence."""
        index = int(row.id.split("-")[-1])
        r = self.rule
        if row.status == "passed":
            if index == self.before_index and r.check not in (
                "subtotal",
                "eventually",
                "api_ui",
            ):
                try:
                    self.before = await self.read(
                        page, r.target, r.check != "count_delta"
                    )
                except (Error, ValueError):
                    self.before = None
            if row is self.r.steps[-1]:
                try:
                    async with asyncio.timeout(r.deadline_ms / 1000 + 3):
                        result = await self.evaluate_rule(page)
                except (ValueError, Error, TimeoutError, RecursionError):
                    result = Finding(
                        r.check, "approved", "skip", "Observation unavailable"
                    )
                row.expected += (
                    f" + Nexus {r.check} (approved, baseline step {self.before_index})"
                )
                row.actual = result.reason
                if result.expected is not None:
                    row.actual += (
                        f" · Expected {result.expected}, observed {result.actual}"
                    )
                if result.status == "fail":
                    row.status = "failed"
                elif result.status != "pass":
                    row.status = "inconclusive"
                self.r.message = f"Nexus {r.check} · {result.status} · {row.actual}"
        await super().capture(page, row, save)


@router.post("/runs")
async def run(request: Request):
    try:
        review = Review.model_validate_json(await body(request))
        job = NexusJob(review)
    except ValidationError as exc:
        raise invalid(exc) from exc
    if len(active) >= 8:
        raise HTTPException(429, "Browser queue full")
    key = job.r.id
    active[key] = job
    task = asyncio.get_running_loop().run_in_executor(pool, run_worker, job)
    task.add_done_callback(lambda _: active.pop(key, None))
    return {"id": key}

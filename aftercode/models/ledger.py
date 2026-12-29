"""Reserve before transmission. Unreported external usage retains the reservation."""

from time import monotonic

from ..atlas.provider import Unavailable
from ..audit.store import database
from ..scout.models import now
from .config import LOCK, Profile, load


def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS ai_usage(
      id INTEGER PRIMARY KEY, at TEXT, provider TEXT,model TEXT,task TEXT,
      status TEXT, latency_ms INTEGER, input_tokens INTEGER,output_tokens INTEGER,
      estimate REAL,held_tokens INTEGER,held_usd REAL,external INTEGER, cached INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS ai_usage_time ON ai_usage(at)")


def totals(c, day: str):
    return dict(
        c.execute(
            """SELECT count(*) requests,coalesce(sum(held_tokens),0) tokens,
    coalesce(sum(held_usd),0) usd,coalesce(sum(held_usd IS NULL AND task!='discovery'),0) unknown
    FROM ai_usage WHERE external=1 AND at>=?""",
            (day,),
        ).fetchone()
    )


class Attempt:
    def __init__(self, p: Profile, task: str, cached: bool = False):
        self.start = monotonic()
        self.profile = p
        self.task = task
        self.cached = cached
        self.input: int | None = None
        self.output: int | None = None
        self.estimate: float | None = None
        self.status = "pending"
        self.latency = 0
        discovery = task == "discovery"
        stamp = now()
        self.tokens = 0 if discovery or cached else p.context
        self.money: float | None = None
        if p.input_price is not None and p.output_price is not None:
            self.money = (p.input_price * p.context + p.output_price * p.output) / 1e6
        if discovery or cached:
            self.money = 0
        with LOCK, database() as c:
            init(c)
            if p.external:
                cfg = load()
                c.execute("BEGIN IMMEDIATE")
                used = totals(c, stamp[:10])
                if cfg.local_only:
                    raise Unavailable("Local-only mode blocks external requests.")
                if cfg.requests is not None and used["requests"] >= cfg.requests:
                    raise Unavailable("Daily external request limit reached.")
                if cfg.tokens is not None and (
                    used["tokens"] >= cfg.tokens
                    or used["tokens"] + self.tokens > cfg.tokens
                ):
                    raise Unavailable(
                        "Daily external token limit cannot cover this request."
                    )
                if cfg.usd is not None and (
                    self.money is None
                    or used["unknown"]
                    or used["usd"] >= cfg.usd
                    or used["usd"] + self.money > cfg.usd
                ):
                    raise Unavailable(
                        "Daily cost limit or missing pricing blocks this request."
                    )
            self.id = c.execute(
                "INSERT INTO ai_usage VALUES(NULL,?,?,?,?,?,0,NULL,NULL,NULL,?,?,?,?)",
                (
                    stamp,
                    p.provider,
                    p.model,
                    task,
                    self.status,
                    self.tokens,
                    self.money,
                    p.external,
                    cached,
                ),
            ).lastrowid

    def finish(self, status: str):
        self.latency = round((monotonic() - self.start) * 1000)
        self.status = status
        p = self.profile
        if self.input is not None and self.output is not None:
            self.tokens = self.input + self.output
            if p.input_price is not None and p.output_price is not None:
                self.money = self.estimate = (
                    p.input_price * self.input + p.output_price * self.output
                ) / 1e6
        with database() as c:
            c.execute(
                "UPDATE ai_usage SET status=?,latency_ms=?,input_tokens=?,output_tokens=?,estimate=?,held_tokens=?,held_usd=? WHERE id=?",
                (
                    status,
                    self.latency,
                    self.input,
                    self.output,
                    self.estimate,
                    self.tokens,
                    self.money,
                    self.id,
                ),
            )


def dashboard() -> dict:
    with database() as c:
        init(c)
        return {
            "today": totals(c, now()[:10]),
            "rows": [
                dict(x)
                for x in c.execute("SELECT * FROM ai_usage ORDER BY id DESC LIMIT 100")
            ],
            "trend": [
                dict(x)
                for x in c.execute(
                    """SELECT substr(at,1,10) day, count(*) requests,sum(status='ok') successes,sum(status NOT IN ('pending','ok','cached')) failures,sum(cached) cached,sum(input_tokens) inputs,sum(output_tokens) outputs,sum(estimate) estimated,sum(estimate IS NULL AND task!='discovery' AND cached=0) unknown FROM ai_usage GROUP BY day ORDER BY day DESC LIMIT 30"""
                )
            ],
        }

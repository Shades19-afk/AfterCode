"""Only validated non-secret settings and opaque credential references reach SQLite."""

import importlib
import re
import threading
import uuid
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator

from ..atlas.provider import MODEL, Unavailable
from ..audit.store import database
from ..bolt.models import digest
from ..scout.models import Strict

Kind = Literal["ollama", "openai", "gemini", "anthropic", "openrouter", "compatible"]
Task = Literal[
    "atlas", "watson", "code", "forge", "embeddings", "requirements", "reports"
]
URLS = {
    "ollama": "http://127.0.0.1:11434/api",
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openrouter": "https://openrouter.ai/api/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "compatible": "",
}
TASKS = {
    "atlas": "Task IDs, dependencies and evidence categories",
    "watson": "Aliased findings, relationships, numeric signals and check labels",
    "code": "Symptom, query, observation labels and bounded source excerpts",
    "forge": "Local only · approved source, symptom, test paths and metadata",
    "embeddings": "Local only · query and up to twelve 420-character source excerpts",
    "requirements": "Local rule parser · no inference",
    "reports": "Deterministic ECHO projection · no inference",
}
SERVICE = "AfterCode.AI"
LOCK = threading.RLock()
SESSION: dict[str, str] = {}


def model_id(name: str) -> bool:
    return bool(
        MODEL.fullmatch(name)
        and not re.search(
            r"(?i)(?:sk-|ghp_|github_pat_|AIza|bearer|[A-Za-z0-9_]{45})", name
        )
        and not name.startswith("managed/")
    )


def validate_url(url: str) -> str:
    try:
        u = urlsplit(url)
        if (
            not u.hostname
            or u.username is not None
            or u.password is not None
            or not re.fullmatch(r"[A-Za-z0-9.:-]+", u.hostname)
            or not re.fullmatch(r"(?:/[\w.-]{1,35})*/?", u.path)
            or ".." in u.path
            or re.search(r"(?i)sk-|AIza|token|[?#\\\s]", url)
            or not (
                u.scheme == "https"
                or u.scheme == "http"
                and u.hostname in {"localhost", "127.0.0.1", "::1"}
            )
        ):
            raise ValueError
        _ = u.port
    except ValueError:
        raise ValueError(
            "Use a trusted HTTPS base or HTTP loopback without credentials or parameters."
        ) from None
    return url.rstrip("/")


class Credential(Strict):
    provider: Kind
    endpoint: str = Field(default="", max_length=256)
    key: SecretStr = Field(default_factory=lambda: SecretStr(""))
    storage: Literal["session", "system"] = "session"

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.provider == "ollama" or self.provider != "compatible" and self.endpoint:
            raise ValueError
        if self.provider == "compatible":
            self.endpoint = validate_url(self.endpoint)
            if (
                self.key.get_secret_value()
                and self.key.get_secret_value() in self.endpoint
            ):
                raise ValueError
        value = self.key.get_secret_value()
        if (
            (not value and self.provider != "compatible")
            or value
            and not re.fullmatch(r"[!-~]{1,4096}", value)
        ):
            raise ValueError
        return self


class Profile(Strict):
    provider: Kind
    model: str
    capability: Literal["chat", "embedding"] = "chat"
    context: int = Field(default=4096, ge=1024, le=8192)
    output: int = Field(default=512, ge=128, le=1536)
    temperature: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    timeout: int = Field(default=60, ge=2, le=120)
    retries: int = Field(default=0, ge=0, le=1)
    cache: bool = False
    device: Literal["auto", "cpu"] = "auto"
    model_mib: int = Field(default=4096, ge=512, le=16384)
    input_price: float | None = Field(
        default=None, ge=0, le=100000, allow_inf_nan=False
    )
    output_price: float | None = Field(
        default=None, ge=0, le=100000, allow_inf_nan=False
    )

    @model_validator(mode="after")
    def valid(self) -> Self:
        if (
            not model_id(self.model)
            or self.output >= self.context
            or self.capability == "embedding"
            and (self.retries or self.cache or self.temperature is not None)
        ):
            raise ValueError
        if self.provider != "ollama" and (
            self.capability == "embedding" or self.cache or self.device != "auto"
        ):
            raise ValueError
        if self.provider == "anthropic" and self.temperature is not None:
            raise ValueError
        return self

    @property
    def id(self) -> str:
        return self.provider + "/" + self.model

    @property
    def external(self) -> bool:
        return self.provider != "ollama"


class Settings(Strict):
    local_only: bool = True
    profiles: list[Profile] = Field(default_factory=list, max_length=40)
    default: str = "off"
    overrides: dict[Task, str] = Field(default_factory=dict)
    concurrency: int = Field(default=1, ge=1, le=3)
    requests: int | None = Field(default=None, ge=0, le=100000)
    tokens: int | None = Field(default=None, ge=0, le=1000000000)
    usd: float | None = Field(default=None, ge=0, le=100000, allow_inf_nan=False)

    @model_validator(mode="after")
    def valid(self) -> Self:
        ids = {p.id: p for p in self.profiles}
        if len(ids) != len(self.profiles):
            raise ValueError
        for task, key in [("default", self.default), *self.overrides.items()]:
            if key == "off":
                continue
            p = ids.get(key)
            if (
                not p
                or (p.capability == "embedding") != (task == "embeddings")
                or task in {"reports", "requirements"}
                or task == "forge"
                and p.external
            ):
                raise ValueError
        return self

    def choose(self, task: Task) -> Profile | None:
        key = self.overrides.get(task, self.default)
        for p in self.profiles:
            if (
                p.id == key
                and task not in {"reports", "requirements"}
                and (task == "embeddings") == (p.capability == "embedding")
                and not (p.external and (self.local_only or task == "forge"))
            ):
                return p
        return None


def init(c):
    c.execute(
        "CREATE TABLE IF NOT EXISTS ai_config(id INTEGER PRIMARY KEY, body TEXT NOT NULL)"
    )
    c.execute(
        "CREATE TABLE IF NOT EXISTS ai_keys(provider TEXT PRIMARY KEY,account TEXT,storage TEXT,endpoint TEXT)"
    )


def load() -> Settings:
    with database() as c:
        init(c)
        row = c.execute("SELECT body FROM ai_config WHERE id=1").fetchone()
        return Settings.model_validate_json(row[0]) if row else Settings()


def save(settings: Settings):
    with LOCK, database() as c:
        init(c)
        c.execute(
            "INSERT OR REPLACE INTO ai_config VALUES(1,?)",
            (settings.model_dump_json(),),
        )


def vault():
    try:
        backend = importlib.import_module("keyring").get_keyring()
        if type(backend).__module__ in {
            "keyring.backends.Windows",
            "keyring.backends.macOS",
            "keyring.backends.SecretService",
            "keyring.backends.kwallet",
        }:
            return backend
    except Exception:  # noqa: BLE001, S110 - never expose OS diagnostics
        pass
    return None


def connections() -> dict:
    with database() as c:
        init(c)
        return {r["provider"]: dict(r) for r in c.execute("SELECT * FROM ai_keys")}


def vault_service(account: str) -> str:
    # Windows backends may address a credential by service alone.
    return SERVICE + "." + account


def secret(row: dict) -> str:
    if row["storage"] == "none":
        return ""
    try:
        token = (
            SESSION.get(row["account"])
            if row["storage"] == "session"
            else vault().get_password(vault_service(row["account"]), row["account"])
        )
        if token:
            return token
    except Exception:  # noqa: BLE001, S110
        pass
    raise Unavailable("Credential missing or locked. Reconnect this provider.")


def erase(row: dict):
    if row["storage"] == "system":
        try:
            store = vault()
            if (
                store.get_password(vault_service(row["account"]), row["account"])
                is not None
            ):
                store.delete_password(vault_service(row["account"]), row["account"])
        except Exception:  # noqa: BLE001 - vault errors are private
            raise Unavailable(
                "Unlock the system vault before removing this credential."
            ) from None
    SESSION.pop(row["account"], None)


def connect(spec: Credential) -> str:
    value = spec.key.get_secret_value()
    account = uuid.uuid4().hex
    storage = spec.storage if value else "none"
    with LOCK:
        old = connections().get(spec.provider)
        if storage == "system":
            try:
                vault().set_password(vault_service(account), account, value)
            except Exception:  # noqa: BLE001 - vault errors are private
                raise Unavailable(
                    "System vault unavailable. Choose session only."
                ) from None
        elif storage == "session":
            SESSION[account] = value
        try:
            if old:
                erase(old)
            with database() as c:
                init(c)
                c.execute(
                    "INSERT OR REPLACE INTO ai_keys VALUES(?,?,?,?)",
                    (
                        spec.provider,
                        account,
                        storage,
                        spec.endpoint or URLS[spec.provider],
                    ),
                )
        except Exception:
            erase({"storage": storage, "account": account})
            raise
    return storage


def disconnect(provider: Kind):
    with LOCK:
        row = connections().get(provider)
        if row:
            erase(row)
        with database() as c:
            init(c)
            c.execute("DELETE FROM ai_keys WHERE provider=?", (provider,))
        settings = load()
        settings.profiles = [p for p in settings.profiles if p.provider != provider]
        if settings.default.startswith(provider + "/"):
            settings.default = "off"
        for t, key in settings.overrides.items():
            if key.startswith(provider + "/"):
                settings.overrides[t] = "off"
        save(settings)


def handle(p: Profile, task: Task) -> str:
    row = connections().get(p.provider, {})
    return "managed/" + digest([task, p.model_dump(), row.get("account")])[:32]

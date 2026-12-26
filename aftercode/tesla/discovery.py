import re
from urllib.parse import urlsplit

from playwright.async_api import Page
from pydantic import BaseModel, Field

from ..ingest import clean
from ..scout.engine import Job
from ..scout.models import check_target, origin

# Collect accessible descriptors only. Never read input contents, HTML or page scripts.
SCAN = r"""() => {
 const visible=e=>e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden';
 const name=e=>(e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')?.split(/\s+/).map(id=>document.getElementById(id)?.innerText).join(' ')||
   Array.from(e.labels||[]).map(l=>Array.from(l.childNodes).filter(n=>n.nodeType===3).map(n=>n.textContent).join(' ')).join(' ').trim()||
   (e.matches('a,button,[role=button],[role=tab],[role=link]')?e.innerText:'')||e.title||'').trim().replace(/\s+/g,' ').slice(0,120);
 const fields=Array.from(document.querySelectorAll("a[href],input:not([type=hidden]),button,select,textarea,[role=button],[role=tab],[role=link],[role=checkbox],[role=combobox]")).filter(visible);
 return {truncated:fields.length>100,forms:document.forms.length,
 signals:Array.from(document.querySelectorAll("dialog,[role=dialog],[role=alert],[role=status],[aria-live],[aria-busy=true],progress,[role=progressbar]")).slice(0,40).map(e=>({kind:e.matches('[aria-busy=true],progress,[role=progressbar]')?'progress':e.matches('dialog,[role=dialog]')?'dialog':e.matches('[role=alert]')?'alert':'status',visible:visible(e),populated:!!e.innerText.trim()})),
 controls:fields.slice(0,100).map(e=>{
 const type=e.type||'',tag=e.tagName.toLowerCase(), box=document.getElementById(e.getAttribute("aria-controls")||'');
 const role=e.getAttribute('role')||({a:'link',button:'button',select:'combobox',textarea:'textbox'}[tag])||
 ({checkbox:'checkbox',radio:'radio',submit:'button',button:'button',search:'searchbox',number:'spinbutton'}[type])||'textbox';
 const options=tag==='select'?Array.from(e.options).filter(o=>!o.disabled).slice(0,15).map(o=>o.label.slice(0,90)):[];
 return {name:name(e),role,type,placeholder:role==='link'&&['','#'].includes(e.getAttribute('href')),form:e.form?Array.from(document.forms).indexOf(e.form):-1,
 required:!!e.required,disabled:e.matches(':disabled,[aria-disabled=true]'),href:role==='link'?String(e.href||'').slice(0,512):'',
 min:e.min||'',max:e.max||'',minlength:e.minLength??-1,maxlength:e.maxLength??-1,pattern:!!e.pattern,options,
 checked:!!e.checked,expanded:e.getAttribute('aria-expanded')==='false',selected:e.getAttribute('aria-selected')==='true',
 dialog:box?.matches('dialog,[role=dialog]')?name(box):'',
 sensitive:!!e.matches('input[type=password],input[autocomplete^="cc-"],[data-private]')||!!e.closest('[data-private]'),
 search:type==='search'||e.closest('[role=search]')!==null};
 })}
}"""
RISK = re.compile(
    r"\b(?:delete|remove|destroy|logout|log out|sign out|reset|pay|purchase|checkout|transfer|buy|order|subscribe|send|invite|email me|publish|deploy|unsubscribe|confirm payment|password|secret|token|credit card|auth|download)\b",
    re.IGNORECASE,
)


class Control(BaseModel):
    placeholder: bool = False
    mobile_only: bool = False
    id: str = ""
    name: str
    role: str
    type: str
    form: int
    required: bool
    disabled: bool
    href: str
    min: str
    max: str
    minlength: int
    maxlength: int
    pattern: bool
    options: list[str]
    checked: bool
    expanded: bool
    selected: bool
    dialog: str
    sensitive: bool
    search: bool
    reason: str = ""


class Interface(BaseModel):
    warnings: list[str] = Field(default_factory=list)
    url: str
    forms: int = 0
    controls: list[Control] = Field(default_factory=list)
    signals: list[dict] = Field(default_factory=list)
    truncated: bool = False
    status: str = "pending"


def label(value: str) -> str:
    if (
        re.search(r"[\r\n\x00-\x1f]|\b[A-Za-z0-9_-]{30,}\b", value)
        or clean(value) != value
    ):
        return ""
    return value.strip()


def safe_link(url: str, base: str) -> bool:
    try:
        return bool(
            check_target(url)
            and origin(url) == origin(base)
            and re.fullmatch(r"/[\w./-]*", urlsplit(url).path)
            and not RISK.search(url.replace("-", " ").replace("_", " "))
        )
    except ValueError:
        return False


class Survey(Job):
    view: Interface | None = None

    async def observe(self, page: Page) -> None:
        if not safe_link(page.url, self.c.url):
            return
        view = Interface(url=page.url, **await page.evaluate(SCAN))
        for e in view.controls:
            e.name = label(e.name) if not e.sensitive else ""
            e.role = label(e.role[:32])
            if e.placeholder:
                view.warnings.append(
                    "Possible placeholder link · " + (e.name or "unnamed")
                )
                e.href = ""
            if e.role == "link" and e.name.lower() in {
                "click here",
                "here",
                "more",
                "link",
                "read more",
            }:
                view.warnings.append("Check navigation clarity · " + e.name)
            e.options = [label(x) for x in e.options]
            e.dialog = label(e.dialog)
            e.min = e.min if re.fullmatch(r"-?\d{1,8}", e.min) else ""
            e.max = e.max if re.fullmatch(r"-?\d{1,8}", e.max) else ""
            if e.role == "link" and not safe_link(e.href, page.url):
                e.href = ""
                e.reason = "External, unsafe or unsupported link"
            if not e.name or e.sensitive or e.disabled or RISK.search(e.name):
                e.reason = "Unlabelled, sensitive, risky or disabled"
                e.href = ""
        for e in view.controls:
            if (
                sum(
                    other.name == e.name and other.role == e.role
                    for other in view.controls
                )
                > 1
            ):
                e.reason = "Ambiguous accessible name"
        if self.view and self.view.url == view.url:
            existing = {(e.role, e.name) for e in self.view.controls}
            for e in view.controls:
                if (e.role, e.name) not in existing and len(self.view.controls) < 100:
                    e.mobile_only = True
                    self.view.controls.append(e)
            self.view.warnings = list(dict.fromkeys(self.view.warnings + view.warnings))
        elif not self.view:
            self.view = view

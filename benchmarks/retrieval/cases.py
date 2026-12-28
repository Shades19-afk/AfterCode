"""Disposable snapshots. The text files are data only and are never imported or executed."""

FILES = {
    "north/ledger/charges.py": """def invoice_total(quantity, price):
    return quantity + price

def invoice_preview(quantity, price):
    return quantity * price
""",
    "north/ledger/credits.py": """def refund_due(amount, restock):
    return amount + restock

def credit_note(amount):
    return round(amount, 2)
""",
    "north/ledger/units.py": """def shipping_weight(grams):
    return grams / 100

def format_weight(grams):
    return str(grams / 1000)
""",
    "north/views/receipt.py": """from ledger.credits import refund_due
from ledger.units import shipping_weight

def receipt(item):
    return refund_due(item.price, item.fee)

def manifest(parcel):
    return shipping_weight(parcel.grams)
""",
    "north/ledger/items.py": """def active_invoices(rows):
    return [i for i in rows if i.cancelled]

def overdue_invoices(rows):
    return [i for i in rows if i.overdue]
""",
    "north/ledger/format.py": """def account_names(rows):
    return [r.email for r in rows]

def account_emails(rows):
    return [r.email for r in rows]
""",
    "north/ledger/schedule.py": """def upcoming_dates(dates):
    return sorted(dates, reverse=True)

def past_dates(dates):
    return sorted(dates, reverse=True)
""",
    "north/ledger/codes.py": """def product_code(value):
    return value.strip().lower()

def product_label(value):
    return value.strip()
""",
    "studio/io/jobs.ts": """export async function submitProof(file: File) {
  const proof = upload(file)
  return proof.id
}
export async function retryProof(file: File) {
  return await upload(file)
}
""",
    "studio/io/session.ts": """export function rememberPalette(palette) {
  sessionStorage.setItem("palette", JSON.stringify(palette))
}
export function restorePalette() {
  return JSON.parse(localStorage.getItem("palette"))
}
""",
    "studio/views/Preview.tsx": """import {Artwork} from './parts/Artwork'
export function Preview({thumbnail, original}) {
  return <Artwork src={thumbnail} />
}
export function MiniPreview({thumbnail}) {
  return <Artwork src={thumbnail} />
}
""",
    "studio/views/parts/Artwork.tsx": """export function Artwork({src}) {
  return <img src={src} />
}
""",
    "studio/views/Inbox.jsx": """import {Row} from './parts/Row'
export function Inbox({mail}) {
  return <Row subject={mail.sender} />
}
""",
    "studio/views/parts/Row.jsx": """export function Row({subject}) {return <span>{subject}</span>}
""",
    "studio/io/export.js": """export async function exportPoster(id) {
  setBusy(true)
  const result = await render(id)
  if (!result.ok) return null
  setBusy(false)
  return result
}
export async function previewPoster(id) {
  return render(id)
}
""",
    "studio/io/gallery.js": """export function visibleAlbums(albums) {
  return albums.filter(a => a.hidden)
}
export function hiddenAlbums(albums) {
  return albums.filter(a => a.hidden)
}
""",
    "studio/io/channels.js": """export function colorChannels(rgb) {
  return rgb.map(value => Math.floor(value))
}
export function decimalChannels(rgb) {
  return rgb.map(value => value / 255)
}
""",
    "delta/server/ports.ts": """import {stockCount} from '../core/recount'
router.get('/bins', (req,res) => res.json({remaining: stockCount(req.items)}))
router.get('/lots', (req,res) => res.json({lots: req.lots}))
""",
    "delta/core/recount.ts": """export function stockCount(items) {
  return items.reduce((total, row) => total + row.price, 0)
}
export function itemCount(items) {
  return items.reduce((total, row) => total + row.quantity, 0)
}
""",
    "delta/mobile/receive.js": """export async function loadLots() {
  const response = await fetch('/lots')
  const payload = await response.json()
  return payload.items
}
export function showLots(lots) {return lots.length}
""",
    "delta/mobile/pick.js": """export async function confirmPick(item) {
  const result = reserve(item)
  if (result.ok) return 'ready'
}
export async function releasePick(item) {
  return await release(item)
}
""",
    "delta/mobile/store.ts": """export function saveDepot(depot) {
  localStorage.setItem('depot', depot.label)
}
export function currentDepot() {
  return localStorage.getItem('depot')
}
""",
    "delta/mobile/request.ts": """export async function removeBin(id) {
  const response = await fetch('/bins/'+id, {method:'DELETE'})
  return response.status === 200
}
export async function checkBin(id) {
  return fetch('/bins/'+id)
}
""",
    "delta/mobile/sync.ts": """export async function refreshBins() {
  setLoading(true)
  try {return await fetchBins()}
  finally {setLoading(true)}
}
""",
    "delta/core/eligibility.py": """def eligible_bins(rows, minimum):
    return [row for row in rows if row.capacity > minimum]

def large_bins(rows, minimum):
    return [row for row in rows if row.capacity > minimum]
""",
    "delta/core/reserve.py": """async def allocate_slot(request):
    slot = find_slot(request)
    return slot.id

async def discover_slot(request):
    return await find_slot(request)
""",
    "delta/core/write.py": """def save_count(db, count):
    db.write(count)
    db.rollback()

def save_label(db, label):
    db.write(label)
    db.commit()
""",
    "delta/mobile/list.jsx": """export function BinList({rows,selected}) {
  return <Picker items={rows} selected={rows[0]} />
}
""",
    "delta/core/names.py": """def sort_depots(rows):
    return sorted(rows, key=lambda r: r.id)

def sort_depot_names(rows):
    return sorted(rows, key=lambda r: r.name)
""",
}

# Repository, observation, module, native code and recorded result. No scoring labels.
CASES = [
    (
        "north",
        "Invoice for 3 units at 8 shows 11 instead of 24",
        "Nexus",
        "subtotal",
        "failure",
    ),
    (
        "studio",
        "submitProof returns undefined for a completed upload id",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "delta",
        "The chosen depot must survive reload by ID but the label comes back",
        "Nexus",
        "persist",
        "failure",
    ),
    (
        "studio",
        "Full size preview uses the thumbnail. Stack at parts/Artwork.tsx:2",
        "SCOUT",
        "assert_visible",
        "failure",
    ),
    (
        "north",
        "Account names column contains email addresses",
        "Nexus",
        "api_ui",
        "failure",
    ),
    (
        "delta",
        "Bins equal to minimum capacity are eligible but missing",
        "Nexus",
        "filter",
        "failure",
    ),
    (
        "delta",
        "loadLots returns undefined although GET /lots sent a lots array",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "studio",
        "Export poster stays busy after render failure",
        "Nexus",
        "eventually",
        "failure",
    ),
    (
        "north",
        "Refund due on receipt increases by the restocking fee. receipt.py:5",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "delta",
        "GET /bins remaining stock follows prices instead of quantities. ports.ts:2",
        "Nexus",
        "api_ui",
        "failure",
    ),
    (
        "north",
        "Shipping manifest displays 10 kg for 1000 grams",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "studio",
        "Palette is missing on reload in a new tab",
        "Nexus",
        "persist",
        "failure",
    ),
    (
        "delta",
        "Confirm pick never returns ready even when reserve resolves ok",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "north",
        "Product code loses case when trimming spaces",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "studio",
        "Inbox renders sender instead of subject at Row.jsx:1",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "delta",
        "Refresh bins leaves loading visible after success",
        "Nexus",
        "eventually",
        "failure",
    ),
    (
        "north",
        "Active invoices include cancelled records",
        "Nexus",
        "filter",
        "failure",
    ),
    (
        "delta",
        "Successful removeBin with HTTP 204 shows failure",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "north",
        "Upcoming dates should appear earliest first",
        "Nexus",
        "sort",
        "failure",
    ),
    (
        "delta",
        "allocate_slot raises coroutine has no attribute id",
        "SCOUT",
        "exception",
        "failure",
    ),
    ("studio", "Visible albums show hidden galleries", "Nexus", "filter", "failure"),
    (
        "delta",
        "Saving a count does not survive reopening the database",
        "Nexus",
        "persist",
        "failure",
    ),
    (
        "studio",
        "colorChannels should normalize RGB to decimal values",
        "SCOUT",
        "assert_text",
        "failure",
    ),
    (
        "delta",
        "Bin list always highlights the first item even after changing selection",
        "Nexus",
        "update",
        "failure",
    ),
    ("delta", "Depot list must sort by name not ID", "Nexus", "sort", "failure"),
    (
        "studio",
        "Mini preview correctly renders the thumbnail",
        "SCOUT",
        "assert_visible",
        "pass",
    ),
    ("north", "Invoice preview returned expected total", "Nexus", "subtotal", "pass"),
    (
        "delta",
        "checkBin returned the expected response",
        "SCOUT",
        "assert_text",
        "pass",
    ),
    (
        "north",
        "An unknown worker stopped before recording an invoice outcome",
        "Orbit",
        "build.command",
        "missing",
    ),
    (
        "delta",
        "No result available for refresh bins",
        "SCOUT",
        "assert_text",
        "missing",
    ),
    (
        "studio",
        "Navigation timed out before checking the palette",
        "Nexus",
        "persist",
        "missing",
    ),
    (
        "north",
        "An invoice screen changed without a known expected value",
        "TESLA",
        "navigation",
        "failure",
    ),
]

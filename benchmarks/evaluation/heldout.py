"""Inert project snapshots. No project code is imported or run."""

FILES = {
    "grove/baskets/money.py": """def net_price(cents, rebate):
    return cents + rebate
def display_price(cents):
    return cents / 100
""",
    "grove/baskets/units.py": """def pack_count(crates, each):
    return crates / each
def split_pack(items, size):
    return items // size
""",
    "grove/sales/counter.py": """from baskets.money import net_price
from baskets.units import pack_count
def till(amount, discount):
    return net_price(amount, discount)
def crate_summary(count, size):
    return pack_count(count, size)
""",
    "grove/actions/capture.ts": """export async function placeOrder(bag){
 const receipt = sendOrder(bag)
 return receipt.number
}
export async function previewOrder(bag){return await preview(bag)}
""",
    "grove/actions/publish.ts": """export async function notifyBuyer(id){
 emit('shipped',id)
 await ship(id)
}
export async function cancelOrder(id){await cancel(id);emit('cancelled',id)}
""",
    "grove/local/preferences.js": """export function keepCurrency(currency){localStorage.setItem("currency","USD")}
export function keepLocale(locale){localStorage.setItem("locale",locale)}
""",
    "grove/local/basket.js": """export function addFruit(fruit){setBasket([fruit])}
export function removeFruit(id){setBasket(basket.filter(f=>f.id!==id))}
""",
    "grove/views/Offer.jsx": """import {Price} from './Price'
export function Offer({base,discounted}){ return <Price amount={base}/> }
""",
    "grove/views/Price.jsx": """export function Price({amount}){return <span>{amount}</span>}
""",
    "grove/baskets/picks.py": """def ripe_only(fruits):
    return [f for f in fruits if not f.ripe]
def unripe(fruits):
    return [f for f in fruits if not f.ripe]
""",
    "grove/network/coupons.js": """export async function coupons(){
 const response=await fetch('/offers')
 const data=await response.json()
 return data.items
}
export function couponCount(data){return data.vouchers.length}
""",
    "grove/views/checkout.js": """export async function checkout(){
 setBusy(true)
 try { await charge() } finally { setBusy(true) }
}
export function resetCheckout(){setBusy(false)}
""",
    "grove/baskets/sort.py": """def cheapest_first(offers):
    return sorted(offers, key=lambda x:x.cost, reverse=True)
def by_rating(offers):
    return sorted(offers, key=lambda x:x.rating, reverse=True)
""",
    "radio/desk/player.ts": """export function selectTrack(track){setCurrent(previousTrack)}
export function replayTrack(){setCurrent(previousTrack)}
""",
    "radio/desk/timer.js": """export function secondsShown(minutes){return minutes / 60}
export function minutesShown(seconds){return seconds / 60}
""",
    "radio/desk/seek.ts": """export function rememberOffset(track,seconds){sessionStorage.setItem(track,String(0))}
export function restoreOffset(track){return Number(sessionStorage.getItem(track))}
""",
    "radio/remote/library.ts": """export async function findArtist(id){
 const meta = fetchArtist(id)
 return meta.name
}
export function getArtist(data){return data.artist}
""",
    "radio/remote/audio.js": """export async function streamSong(id){
 const response=await fetch('/media/'+id)
 if(response.status===200) throw Error('unavailable')
 return response.blob()
}
""",
    "radio/desk/gallery.tsx": """import {Portrait} from '../skin/Portrait'
export function Cover({album,artist}){return <Portrait src={artist.photo} />}
""",
    "radio/skin/Portrait.tsx": """export function Portrait({src}){return <img src={src}/>}
""",
    "radio/queue/exports.py": """def playlist_names(tracks):
    return [t.artist for t in tracks]
def artist_names(tracks):
    return [t.artist for t in tracks]
""",
    "radio/queue/feed.py": """def free_episodes(items):
    return [x for x in items if x.premium]
def premium_episodes(items):
    return [x for x in items if x.premium]
""",
    "radio/queue/air.py": """def broadcast_order(clips):
    return sorted(clips, key=lambda c:c.title)
def alphabetize(clips):
    return sorted(clips, key=lambda c:c.title)
""",
    "radio/desk/buffer.js": """export async function bufferTrack(url){
 setLoading(true)
 await download(url)
 setLoading(false)
}
""",
    "radio/queue/art.py": """async def resize_cover(img):
    result = scale_async(img)
    return result.width
""",
    "ferry/lib/fees.ts": """export function levy(fare,percent){return fare * percent}
export function serviceFee(fare){return fare * 0.02}
""",
    "ferry/client/ticket.ts": """import {levy} from '../lib/fees'
export function ticket(fare){return fare+levy(fare,5)}
""",
    "ferry/io/manifest.py": """def archive_passenger(db, passenger):
    db.write(passenger)
    db.rollback()
def archive_crew(db, crew):
    db.write(crew)
    db.commit()
""",
    "ferry/io/calendar.py": """def available_sailings(trips):
    return [t for t in trips if t.open_seats >= 0]
def sold_out(trips):
    return [t for t in trips if t.open_seats == 0]
""",
    "ferry/lib/zones.js": """export function deckCodes(rows){return rows.map(r=>r.port)}
export function portCodes(rows){return rows.map(r=>r.port)}
""",
    "ferry/client/sailing.jsx": """export function Sailing({arrival,departure}){return <Board departure={arrival}/>}
export function Board({departure}){return <b>{departure}</b>}
""",
    "ferry/io/weather.js": """export async function tide(){
 const response=await fetch('/tide')
 const data=await response.json()
 return data.height
}
""",
    "ferry/client/transfer.js": """export async function changePier(value){
 setPier(value)
 await reloadTrips(pier)
}
export function currentPier(){return pier}
""",
    "ferry/client/confirm.js": """export async function reserveSeat(id){
 const confirmation = reserve(id)
 return confirmation.code
}
export async function releaseSeat(id){return await release(id)}
""",
    "ferry/client/alerts.js": """export function warningBanner(msg){setWarning(oldMessage)}
export function clearWarning(){setWarning(null)}
""",
    "ferry/lib/travel.py": """def trip_minutes(hours, minutes):
    return hours + minutes
def day_minutes(days):
    return days * 1440
""",
}
# Each extra signal is a separate normalized observation in the same workflow.
CASES = [
    (
        "grove",
        "Till price rises by 4 on a rebate of 4. Frame sales/counter.py:4",
        "Nexus.subtotal",
    ),
    (
        "grove",
        "Pack count for 4 crates with 2 items each shows 2 units",
        "SCOUT.assert_text",
    ),
    (
        "grove",
        "placeOrder returns undefined number before the order finishes",
        "SCOUT.assert_text",
    ),
    (
        "grove",
        "Buyer sees shipped event before shipping completes",
        "SCOUT.assert_visible",
    ),
    ("grove", "Currency always returns to USD on reload", "Nexus.persist"),
    (
        "grove",
        "Adding fruit replaces the whole basket instead of extending previous state",
        "Nexus.update",
    ),
    (
        "grove",
        "Offer component shows base amount despite discount. Trace views/Price.jsx:1",
        "SCOUT.assert_text",
    ),
    (
        "grove",
        "Ripe only results include green fruit and exclude ripe entries",
        "Nexus.filter",
    ),
    ("grove", "Coupons are empty. API returns vouchers in the payload", "Nexus.api_ui"),
    ("grove", "Checkout remains busy after payment success", "SCOUT.assert_visible"),
    ("grove", "Cheapest offers are ordered most expensive first", "Nexus.sort"),
    (
        "radio",
        "selectTrack keeps displaying the previous track after selection",
        "Nexus.update",
    ),
    ("radio", "Two minutes shows 0.033 seconds instead of 120", "SCOUT.assert_text"),
    ("radio", "Playback offset resets to zero after refresh", "Nexus.persist"),
    (
        "radio",
        "findArtist returns undefined name while a promise is pending",
        "SCOUT.assert_text",
    ),
    (
        "radio",
        "streamSong throws unavailable for a successful status 200 response",
        "SCOUT.exception",
    ),
    (
        "radio",
        "Cover shows artist photo in place of album art, at skin/Portrait.tsx:1",
        "SCOUT.assert_visible",
    ),
    (
        "radio",
        "Playlist names contain artist field instead of track title",
        "Nexus.api_ui",
    ),
    ("radio", "Free episodes include premium items only", "Nexus.filter"),
    (
        "radio",
        "Broadcast order should follow air time, plays alphabetically",
        "Nexus.sort",
    ),
    (
        "radio",
        "Loading indicator persists after a failed buffer download",
        "SCOUT.assert_visible",
    ),
    (
        "radio",
        "resize_cover raises coroutine has no width on a large image",
        "SCOUT.exception",
    ),
    (
        "ferry",
        "Ticket total for fare 10 and 5 percent levy is 60. client/ticket.ts:2",
        "Nexus.subtotal",
    ),
    (
        "ferry",
        "Archived passenger missing on database reopen, crew survives",
        "Nexus.persist",
    ),
    (
        "ferry",
        "Available sailings include full trips with no open seats",
        "Nexus.filter",
    ),
    ("ferry", "Deck codes display port field instead of deck", "SCOUT.assert_text"),
    ("ferry", "Sailing board shows arrival in departure slot", "SCOUT.assert_text"),
    (
        "ferry",
        "Tide value is empty, API payload nests height in readings",
        "Nexus.api_ui",
    ),
    (
        "ferry",
        "changePier refreshes trips for previous pier after state update",
        "Nexus.update",
    ),
    (
        "ferry",
        "reserveSeat returns undefined code before server completion",
        "SCOUT.assert_text",
    ),
    (
        "ferry",
        "Warning banner displays previous message. Separate package install conflict recorded",
        "Nexus.update",
        "Orbit.deps.conflict",
    ),
    (
        "ferry",
        "Trip minutes for 2 hours 15 minutes shows 17. Separate runtime version check failed",
        "Nexus.subtotal",
        "Orbit.runtime.version",
    ),
    (
        "radio",
        "Track selection check passed and failed with same track",
        "Nexus.update",
        "Nexus.update:pass",
    ),
    (
        "grove",
        "Coupon response check has opposite outcomes for identical input",
        "Nexus.api_ui",
        "Nexus.api_ui:pass",
    ),
    (
        "ferry",
        "No trace available after opening the pier chooser",
        "SCOUT.assert_text:missing",
    ),
    (
        "radio",
        "Air queue changed but expected order was not specified",
        "TESLA.navigation",
    ),
    (
        "grove",
        "Checkout runner stopped before recording an outcome",
        "Nexus.persist:missing",
    ),
    ("grove", "Locale correctly restored after refresh", "Nexus.persist:pass"),
    ("radio", "Artist list matches the expected names", "SCOUT.assert_text:pass"),
    ("ferry", "Crew archive survived database reopen", "Nexus.persist:pass"),
]

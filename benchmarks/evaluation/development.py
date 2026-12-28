FILES = {
    "pond/src/cart.ts": "export function totalDue(n:number, cost:number){return cost-n}",
    "pond/src/show.tsx": "export function Receipt({sum}){return <Badge value={0}/>}",
    "pond/src/cache.py": "def store(value):\n    disk.write('')",
    "pond/src/status.js": "export function begin(){setBusy(true); setBusy(true)}",
}
CASES = [
    ("pond", "totalDue for 5 at 3 shows -2", "Nexus.subtotal"),
    ("pond", "Receipt shows zero for every value", "SCOUT.assert_text"),
    ("pond", "Store returns empty after restart", "Nexus.persist"),
    ("pond", "Busy indicator remains visible", "Nexus.update", "Nexus.update:pass"),
    ("pond", "Receipt looks correct", "SCOUT.assert_visible:pass"),
]

# AfterCode website

This is a standalone static build for the 0.12.0 local preview. The web server for the application remains separate. The website requires no database, API key or running dashboard.

## Run locally

Use Node 24. From the directory containing `launch/`, run

```sh
npm --prefix launch ci --ignore-scripts
npm --prefix launch run build
npm --prefix launch run preview
```

Open [the local website](http://127.0.0.1:4321/). Set `PORT` to use another loopback port. Stop with Ctrl+C. Use an HTTP server because the routes, fonts, modules and search index use root-relative paths. For the prebuilt site ZIP, extract it and run `python -m http.server 4321 --bind 127.0.0.1` in the extracted root. That simple Python server uses its own 404 response.

## What to explore

- `/demo/` runs the original note and profile handlers from `examples/scout/index.html` in a miniature DOM. Temporary in-memory storage isolates the profile from the visitor’s data. Reload remounts the sample. The evidence panel uses separately recorded SCOUT runs, including an actual browser refresh. The corrected controls are supplied fixtures. The recorded 76-second walkthrough has a text transcript.
- `/product/` indexes 21 tools. The 18 dashboard destinations already support hash navigation. Mission Control, WATSON and AI Evaluation enter Audit Centre. Confirm a link in the guidance dialog to open `http://127.0.0.1:8765/` in a new tab. A browser may block navigation from a secure site to loopback. The dialog shows the address and setup guide. This site makes no background probe.
- `/how-it-works/` separates the synthetic example, the independent WATSON example and the FORGE screenshot produced with a provider double. No candidate was executed or applied.
- `/benchmarks/` exposes counts, denominators, warning thresholds and limitations from the frozen synthetic studies. Download the filtered aggregates from `/studies.json`. Keep predictions, missing evidence and functional verification distinct.
- `/docs/` contains 11 searchable guides. `/download/` lists exact bytes, requirements and SHA-256 for each local package. The main CTA downloads the prebuilt ZIP.

## Build and inputs

`catalog.mjs` owns feature and package descriptions. `build.mjs` renders route directories, a 404 document, search index, download manifest, checksums, sitemap and robots file. `ui.mjs`, `docs.mjs` and `studies.mjs` render trusted, curated data only. `tour.js` adds native dialogs, search, comparisons and the lazy demo. Fonts are local Instrument Sans and Geist Mono with their OFL licenses. Full PNGs remain available behind smaller WebP previews.

The independent build uses the included `inputs/` and `media/` snapshots. The build checks each archive against its manifest and checks the screenshot inputs. A failed build leaves the previous output in place. From `launch/dist/downloads` run `sha256sum -c SHA256SUMS.txt` to check all four files.

To refresh inputs **in the original repository only**, use Python 3.12, the recorded revision and the original local artifacts. Set `AFTERCODE_RELEASES` to their directory and run `npm --prefix launch run prepare-inputs`. The script checks the three source packages against pinned digests, selects runtime files and reviewed public guides, preserves the VSIX and derives an application source ZIP from `591e041`. The website ZIP and npm tarball have different hashes from the private packages because the public document set excludes internal handoffs. The originals stay untouched. The recorded CLI and MCP example in `inputs/tiny.json` contains selected fields from inspecting `examples/tiny`.

There was no separate Milestone 11 bundle or `DISTRIBUTION.md` in this checkout. These are local previews. There is no public license, registry package, marketplace listing, native installer or published release.

To refresh evidence, use an isolated development environment with the application dependencies, a built dashboard and local Chromium. Run `npm --prefix launch run capture`, then `npm --prefix launch run thumbnails`. Capture uses the bundled synthetic targets, disposable storage and a mocked FORGE response. Review every image, trace and aggregate for private information before accepting it. Rebuild and test after changing any snapshot. To refresh the original social card, run the screenshots command and review `launch/qa/final/share.png` before replacing `launch/share.png`.

## Verification

Set `CHROME_BIN` to a local Chromium executable if it differs from `/usr/bin/chromium`. After building, run

```sh
npm --prefix launch run format
npm --prefix launch test
npm --prefix launch run screenshots
npm --prefix launch run audit
```

The test server uses an ephemeral loopback port. Results, Lighthouse scores and screenshots are written to `launch/qa/`. The optional `npm --prefix launch run check-dashboard` command requires a separately started disposable dashboard on port 8765. It opens each destination through its guidance dialog and blocks non-GET requests. The project’s `python scripts/layout.py http://127.0.0.1:4321 site` check additionally uses the bundled PIXEL axe script.

## Hosting and rollback

Serve only the contents of `launch/dist/` at the root of a static origin. Use directory index files, trailing-slash redirects, `404.html` for missing paths with status 404, correct font and JavaScript MIME types, byte ranges for WebM and attachment delivery for the downloads. Enable compression for text. Keep all dashboard services private. The preview server binds to loopback and is only for development.

The default build disallows crawlers and uses a loopback sitemap. For an authorized future release, set `SITE_ORIGIN` to the actual HTTPS origin without a trailing slash and rebuild. This enables indexing, canonical URLs, absolute Open Graph URLs and the production sitemap. No host has been selected. The local test used the reserved `https://aftercode.example` solely to exercise this configuration. Never publish a build carrying that value.

All 42 non-root pages accept slashless paths through the preview server’s 308 redirects. Legacy homepage fragments `#tour`, `#shot` and `#zoom` lead to the explorer. `#workflow`, `#privacy`, `#faq`, `#install` and `#transcript` lead to their corresponding pages. `#demo` remains interactive on the homepage. See `routes.json` for the full list. To roll back, restore the previous complete static directory with its matching download manifest. No database migration is involved.

## Review limits

Before any publication, confirm distribution rights, license and attribution, choose a domain, retest the real hosting configuration and check macOS, Windows, native VS Code, Safari, Firefox, physical devices and assistive technology. The Chromium tests are automated lab evidence. No external project, paid provider, production deployment or human usability study was part of this review.

## Recorded review

The launch design borrows the reference's editorial scale, paced section entrances and mobile menu rhythm. The angular mark, two-stroke underline, typography, fixture comparison and workflow use AfterCode assets. The first review corrected the documentation grid and tight tracking. The second refined small-screen line breaks, controls and the social card. Further checks corrected cropped motion, three screenshot paths and overflow at 200% CSS zoom.

| Check | Observed result |
| --- | --- |
| Static navigation | 43 page loads and refreshes, 42 directory redirects, 171 distinct targets checked against routes, fragments, local assets or allowed external destinations. Custom 404 passed. |
| Chromium | 354 layout checks including widths 320, 375, 390, 768, 1024, 1440 and 1920, 200% CSS zoom on each route and ten fixture states. No unexpected requests or console errors. |
| Accessibility | 53 automated axe scans with no reported WCAG A or AA tag violations. The project’s separate site check passed at eight widths including 360 and 1366. Keyboard menu, Escape, focus return, touch navigation, reduced motion, pause, search and copy were exercised. No compliance claim. |
| Synthetic demo | Both original assertions failed and both supplied corrections passed in SCOUT. Both web examples, comparison, replay and the silent video played in Chromium. |
| Downloads | Five browser downloads including the hero and four centre options matched the recorded filenames, byte lengths and SHA-256 digests. |
| Package checks | A clean ZIP server returned four sample warnings. Local tarball install and uninstall preserved history. The MCP client read environment and sample results. Three VSIX commands passed with a simulated editor host. The extracted source built and passed TypeScript in a clean directory. All 21 links reached the expected dashboard destinations using a temporary database. |
| Static checks | Node 24 clean install, production build, Prettier, Ruff lint and format passed. The application source and frozen benchmark records were unchanged. |

Mobile Lighthouse 13.9.1 measured the loopback homepage with production metadata at **98 performance, 100 accessibility, 100 best practices and 100 SEO**. First contentful paint was 0.9 s, largest contentful paint 2.4 s, total blocking time 40 ms and layout shift 0.001. The crawler-blocked local configuration scored 97, 100, 100 and 66 respectively. The initial site run transferred 1,244 KiB and the final run transferred 333 KiB after responsive thumbnails and other changes. These are individual lab observations. Remaining opportunities include CSS delivery, compression and repeat measurements on real hosting.

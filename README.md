# ServiceBinder: Car Log & PDF (iPhone) — Public Docs & Sample Packet

Public companion site, offline resale PDF sample, AEO comparison guides, and legal/support pages for **ServiceBinder: Car Log & PDF** — an offline-first iOS SwiftUI car maintenance logbook with on-device Apple Vision receipt OCR, Next-Up oil interval tracking, and one-page summary or numbered receipt-appendix resale PDF exports.

- **App Store (US / CA / AU / NZ / UK, iOS 17+)**: [Download ServiceBinder on the App Store](https://apps.apple.com/us/app/servicebinder-car-log-pdf/id6844773832)
- **Live Companion Website**: [yingjieapple2026-tech.github.io/servicebinder-docs](https://yingjieapple2026-tech.github.io/servicebinder-docs/)
- **Sample Output**: [Fictional Two-Page Resale Packet PDF](https://yingjieapple2026-tech.github.io/servicebinder-docs/samples/sample-resale-packet.pdf) (1-page summary lists up to the latest 14 records and total logged spend; Pro CSV exports the full log)
- **Pricing & Privacy**: Free tier covers 1 vehicle and up to 5 full service logs (including offline Apple Vision receipt OCR, photo attachments, oil-interval tracking, and watermarked PDF previews). Lifetime Pro is a one-time $19.99 USD purchase (zero subscription, zero account, zero cloud upload).

## Guides & Comparisons

- [CARFAX Car Care Alternative for iPhone (Offline, No Account)](https://yingjieapple2026-tech.github.io/servicebinder-docs/carfax-car-care-alternative.html)
- [How to Build a Car Maintenance PDF Binder Before Selling Privately](https://yingjieapple2026-tech.github.io/servicebinder-docs/car-maintenance-resale-pdf-guide.html)
- [Best Offline Car Maintenance Log Apps for iPhone (2026 Comparison)](https://yingjieapple2026-tech.github.io/servicebinder-docs/offline-car-maintenance-apps-iphone.html)

## Legal & Support

- [Privacy Policy (Data Not Collected)](https://yingjieapple2026-tech.github.io/servicebinder-docs/privacy.html)
- [Terms of Use (EULA)](https://yingjieapple2026-tech.github.io/servicebinder-docs/terms.html)
- [Support & FAQ](https://yingjieapple2026-tech.github.io/servicebinder-docs/support.html)
- [Machine-Readable Summary (`llms.txt`)](https://yingjieapple2026-tech.github.io/servicebinder-docs/llms.txt)

## Build the Pages export

Run `./scripts/build.sh` from a checkout with Node 22+ and Python 3 before publishing.
Commit the generated sitemap files, robots.txt and scripts/page-dates.json with the edited documents.
The build fingerprints each page. For a substantial change to an embedded tool or structured data only,
update that page's date in the ledger as well. The [host rules](https://yingjieapple2026-tech.github.io/robots.txt)
are scoped to this directory and maintained in the host repository.

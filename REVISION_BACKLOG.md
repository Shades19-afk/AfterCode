# Revision backlog

Proposed order for a separate owner-authorized phase. No revision work has started.

## P0 · Resolve before release

1. Reconcile the missing 7B–9, final 10 and 11 work with base 31ddcac. Compare package identities, CLI, permissions, database migrations and evidence formats before merging anything. Recover and run the missing regression and benchmark cases. Keep frozen evidence byte-identical.
2. Validate each execution boundary in isolation. Keep JUDGE and Docker unavailable until fail-closed verification, network and filesystem isolation, cancellation, independent regression evidence and cleanup are demonstrated. A successful FORGE proposal cannot satisfy this gate.
3. Verify a complete install, restore and removal on Windows, macOS and Linux. Test native editor activation, optional browser discovery, local provider availability, vault disconnect and local-only enforcement. Review privacy, dependency notices, signing and public licensing with the owner.

## P1 · Evidence and usability

- With authorization, use disposable local copies of AFTERFRAME and DocuMind. Have developers complete first inspection, triage, approval and recovery tasks. Record task time, wrong turns, trust calibration and false positives separately from automated timings.
- Test keyboard, screen readers, native 200% zoom, touch and high contrast with long histories and interrupted jobs across engines. Give standalone visual and performance runs a cooperative stop contract.
- Unify standalone reports, traces and source navigation with the audit detail where stable references exist. Surface change-specific assertions only when the actual requirements engine is available.
- Profile retained heap over repeated hours-long sessions, response size and browser frame cost. Measure large project lists and report paging beyond the current 48-audit overview. Track navigation latency alongside initial script bytes.

## P2 · Launch follow-up

Review the site, public documentation URLs and walkthrough against the reconciled release. Re-record if behavior changes. Confirm account ownership, package names, redistribution rights and support policy separately before publishing.

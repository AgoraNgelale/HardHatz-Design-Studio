# HardHatz proposal factory

Generates individual, non-live prospect site concepts from the approved Backflow and Septic masters. No additional repository or subscription is required for each preview. A single commit on main deploys the entire batch with GitHub Pages.

## Production workflow

1. Qualify apparently local, independent backflow or septic businesses with a publicly listed business email, regardless of website quality; use the stable HH prospect ID.
2. Verify company identity, actual services, location and public business telephone against the official site or authority. Read the source, don't treat an email domain or a registry listing as a complete business profile.
3. Make a JSON array of profiles following the input example (one to three services, each with a source; source-linked business facts, a unique preview ID, and research date).
4. Run `python tools/personalization/personalize.py batch.json --report /tmp/preview-report.csv`. Output: `assets/previews/<preview_id>/index.html` and a private CSV with links joined by prospect ID.
5. Inspect the generated pages (including mobile, contact preview and brand spelling). Commit approved individual previews and `proposal.css` to main. Pages publishes the directories with shared master CSS, JS and photos.
6. Match the report to the private prospect queue, verify contact eligibility and address, and separately approve outreach. No emails are sent by this generator.

A profile is a **reviewed content input**, not an automated crawler. The generator checks formatting, presence of sources, duplicated IDs, escaped content and absence of demo facts. It cannot determine whether a website's claims are accurate, current or licensed. The research/approval step remains required.

## Design and data guardrails

- Shared design and photo assets are loaded from the two master directories. Each preview uses the company's real name, sourced local copy, real service list (1–3 actual services), monogram and phone if verified. Service photos are industry illustrations, not the company's actual work.
- Backflow service cards and detail pages select matching photo subjects automatically: home, commercial, irrigation, drainage, general testing, repair, installation, and multiple-device inspections. Generic test/repair/install photos rotate deterministically across businesses. Each preview clearly labels all stock photography as illustrative. Septic imagery is unchanged.
- No invented reviews, ratings, promises, staff, credentials, client projects or copied logo. A company-supplied logo or real photography can be added after the necessary permissions; do not hotlink or scrape protected content.
- Small persistent independent-concept label and official site link, noindex/nofollow, no navigation pretending to be official. Draft forms are local-only, phone clicks open a preview dialog; CSP blocks outbound form submission and network requests.
- Don't commit emails, personal data, private prospect queues, or commercial footer addresses. Keep reviewed input batches and reports private. No public index of the previews; Pages URLs are nonetheless public, not access-controlled.
- Don't publish a proposal as the real business site without its approval. Confirm copy, brand assets, credentials, service promises and contact integrations during onboarding.
- The generator accepts a batch of any reasonable size. It validates all records first (a bad record stops the entire batch); failure does not generate a partial batch. Use 250 verified rows weekly as the acquisition production goal, not a guarantee of replies.

## Tests

`cd tools/personalization && python -m unittest -v test_personalize.py`

Tests cover actual service card count, safe form, no live call, URL escaping, source/ID validation, duplicate rejection and a 250-record synthetic batch. Source accuracy and device layout still need human review.

## Client launch

Keep the proposal static. For signed clients, connect domain and approved GoHighLevel forms / contact routing, then test lead intake, pipeline, missed-call handling, reminders and any enabled workflows. Do not turn on outreach or lead delivery from these draft pages. GHL's snapshots and custom values can speed repeatable onboarding without provisioning a sub-account for each cold prospect.

## Brand audit (required in batch preview generation)

`python tools/personalization/brand_audit.py batch.json --out /tmp/brand-audit.json`

The batch pipeline automatically audits any confirmed accessible company site before rendering. A previously reviewed palette is reused. Strong logo palette or declared site-theme evidence is applied automatically; an accessible site with ambiguous brand evidence is held for a focused brand review instead of silently choosing default colors. Known but inaccessible company sites are deferred into a distinct branding-unavailable review queue; companies with no identified site can use an explicitly reported template fallback. Registry pages themselves are never treated as the company brand. Actual logo image reuse remains subject to authorization; an independent text mark is used in public concepts. The optional standalone audit is also useful for troubleshooting.

The audit discovers logo candidate URLs, logo pixel palettes (Pillow is optional), page CSS color candidates and Wix site's declared theme palette. It checks robots rules, uses limited requests and does not retry blocked sites. It does not establish logo ownership or permission, and site-builder defaults/first-image candidates can be misleading.

Review the source logo or actual theme before adding a profile's optional `brand_palette` object:
`{"primary":"#123456","secondary":"#DFA43C","source_url":"https://example.com/","evidence":"logo","reviewed":true}`.
Secondary is optional; the original gold stays when only one brand color is reliable. The generator maps the original template colors to the reviewed hues while maintaining approximate relative luminance, preserving the layout, motion and visual hierarchy. Shared brand styles are rebuilt from the masters when a branded batch is generated. For uncertain palettes, omit the field; the original master is retained. No company logo is copied or hotlinked to the public proposal until permission is verified.

## Logo extraction and learning

See [Logo Lab](LOGO-LAB.md) for private original-asset extraction, OCR, optional vision model scoring, reviewed labels, trainable candidate ranking, and held-out validation.


## Batch personalization v2

Stage a reviewed company batch, optionally combining it with a private brand review file keyed by prospect ID:

`python tools/personalization/batch_pipeline.py reviewed-profiles.json --brand-reviews reviewed-brands.json --out /tmp/staged-previews --report /tmp/qa.csv`

Each brand review contains the official `website`, `identity_reviewed: true` and optional `brand_palette` (existing schema) and `brand_style: {"category":"bold","source_url":"https://example.com/","reviewed":true}`. Supported broad typography categories: sans, bold, condensed, serif, italic. These create independent text-only marks, not reconstructed logos or exact font claims. Set a reviewed field to null to remove it; if a logo cannot be recovered, keep the site-theme palette only if it has been reviewed, otherwise keep the master. Brandfetch provider data is never fed into training, permanent assets or this review output by default.

The batch checks domain identity before merging a reviewed brand, validates the draft, isolates invalid/duplicate rows, and writes a private SHA-256/quality/status report with explicit HOLD reasons. The output is staged, not published. Inspect the actual company facts, visuals and mobile interactions before committing only the staged pages you approve. Old staged files are not an approval signal: use the current run report and a fresh output directory. No outbound contact or publishing is performed automatically.

Run `python -m unittest -v test_personalize.py test_batch_pipeline.py test_logo_discovery.py` from this directory.


### Directory-sourced first-site concepts

Use the optional `reference_kind: "registry"` when an official company site is not confirmed but an official business listing provides the company's trading name, service category, and location. In this mode `website` is the published HTTPS reference listing, not a claimed company website. The generated links say "Source listing" and coverage is phrased as business location with availability to be confirmed. Never claim the company has no website solely because one is not found; never invent service types, reviews, credentials, owners, service areas, or delivery promises. Keep the source profile and recipient email private.

## Owner / operator portraits

Every non-live prospect Home and About page uses one of four clearly labeled, illustrative contractor portraits (two per service niche). The Home portrait floats over the original service photo in the hero; the About page displays it at full size. The shared JavaScript chooses a consistent image from the company name, lazy-loads it on the homepage, and never adds a sample image to an indexable live site. These people are fictional, not actual company owners.

If the business provides an actual owner/operator photo or explicitly grants permission to use its genuine photo, save the authorized, optimized image under `assets/previews/<preview_id>/` (e.g. `owner-photo.webp`) before running the generator. Add a reviewed profile field: `"owner_portrait":{"approved":true,"name":"Owner Name","filename":"owner-photo.webp","source_url":"https://example.com/about"}`. The generator checks approval, a safe local image filename, asset existence and source URL, and renders the same photo with the owner's name on both Home and About. Keep evidence of permission privately; do not invent a name or pass a downloaded logo/public image as approved. Confirm that the person pictured is actually the owner/operator. On production launch retain only approved real photography; no sample portrait should survive public activation.

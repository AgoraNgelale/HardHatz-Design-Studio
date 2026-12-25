# HardHatz prospect refill

A **private queue** that replenishes the next 300 ready-to-contact prospects. It does not send
emails, create campaigns, upload prospect records into public GitHub, or buy credits. The
existing Monday wave remains separate.

## Assembly line

1. Queue manager: persistent private state, counts ready, tracks previously discovered and
   contacted businesses and excludes duplicates. It stops all discovery work if 300 are ready.
   If enough candidates are already in progress, process those before spending on more searches.
2. DataForSEO: Google Maps Live Advanced discovery, one city/keyword at a time, max depth 100.
   Records from earlier searches are imported first. New hits are candidates, not verified businesses.
3. Website researcher: read only public company pages, respect robots, cap requests, do not
   guess addresses, bypass access blocks, collect personal addresses for unrelated people, or
   buy lists. Extract published business-contact candidates with exact source URLs and literal
   service evidence. A blank Maps website does not mean the company has no website.
4. Review packet: confirm company identity, independent small-business ownership, current trade certification/license, relevance, service facts, contact source and
   accurate copy. Include real target and related service businesses regardless of website quality or absence.
   Preliminary ownership/fit labels are review work, not disqualifiers. Prioritize public email
   candidates and failed website fetches for source review; a fetch failure alone does not prove
   the site is broken. Verify actual business identity and the published contact before checking.
   Other trades remain in expansion_review until a suitable template is mapped.
5. Bulko: check marketing suppression first, then verify the approved published business
   address. Only valid addresses proceed; unknown, catch-all, invalid and suppressed are held.
   Recheck current suppressions before actual sending in Bulko. No campaign-launch endpoint.
6. GitHub generator: makes static noindex previews from reviewed profiles and stages them in
   private storage; run existing visual/content checks before publishing allowed demo folders.
   Copy the staged previews into the existing public demo repository (no emails, queue or
   credential files), publish using normal GitHub Pages workflow, verify the exact live URL.
7. Confirm published preview and draft copy: produce a private, ready-to-review CSV with
   personal opening, actual preview link, accurate commercial offer, business address and opt-out.
   A separate user approval is still required for any Bulko campaign/import/send. Legacy staged profiles without qualification evidence must supply that evidence during mark-ready.
8. Use GHL/Bulko to update reviewed lifecycle state, including scheduled/contacted/replied/client/
   exited/opted_out. Closed business and suppression stays tracked forever; preview retirement
   is handled by the separate archive tool, never by the refill program.

## Run locally (Python standard library)

Keep queue, review packets, API keys, mailing address, staging outputs and exports **outside
the public Git repository**. Use a private durable workspace and make a private backup.

    python tools/acquisition/refill.py --state /private/hardhatz-refill seed /private/existing-hardhatz-acquisition
    python tools/acquisition/refill.py --state /private/hardhatz-refill plan
    python tools/acquisition/refill.py --state /private/hardhatz-refill cycle

The default cycle is read-only and never calls an external provider. Choose a reviewed budget
before live calls. Set DATAFORSEO_LOGIN, DATAFORSEO_PASSWORD, and BULKO_API_KEY securely in the
runner environment; never paste keys into source code, logs, public repositories or chats.
The API key must allow verification and suppression checks, and is not used for sending.
The two provider adapters fail closed on unknown response shapes and do not automatically retry
a possibly billed request.

Example pilot **only after budget and account access are approved**:

    python tools/acquisition/refill.py --state /private/hardhatz-refill cycle --live --max-sites 10 --max-searches 4 --max-verifications 25

A live cycle uses existing candidate sites first, verifies reviewed contacts, searches additional
markets if the backlog is too small, and stages verified profiles. Daily hard caps in config.json
are maxima, not permission to spend. Each requested external call counts against its daily cap
even if its result is uncertain; actual DataForSEO costs are recorded where supplied. No automatic
top-ups. A failed query is held until checked rather than retried at another endpoint.

Export the next source-review packet:

    python tools/acquisition/refill.py --state /private/hardhatz-refill export-review --limit 100

For each approved record, pass a reviewed JSON array to the review command. Required fields:
id (queue ID), approved, identity_reviewed, relevant_business, public_business_contact_reviewed,
email, email_source, profile (the existing personalization schema), independent_business_reviewed, certification_reviewed, ownership_source and certification_source. All five review flags
must be true, with HTTPS sources for ownership and current trade credential evidence. Suggested profiles are drafts and must be checked. Existing prior verification
does not substitute for a current suppression/validity check.

    python tools/acquisition/refill.py --state /private/hardhatz-refill review /private/reviews.json
    python tools/acquisition/refill.py --state /private/hardhatz-refill stage

After the staged preview is visually checked and published, pass a reviewed JSON array with
id, preview_url, visual_reviewed, published_verified, copy_reviewed, personalized_opening
(a factual sentence grounded in the business), optional salutation. Provide a text file with
the approved business mailing address (private). This marks candidates READY FOR APPROVAL, not
approved to send:

    python tools/acquisition/refill.py --state /private/hardhatz-refill mark-ready /private/qa.json --mailing-address-file /private/mailing-address.txt
    python tools/acquisition/refill.py --state /private/hardhatz-refill export-drafts

For lifecycle status imports, use a JSON array of id, status and reviewed:true. Use status
scheduled, contacted, replied, onboarding, client, exited or opted_out after confirming the
actual service/CRM state:

    python tools/acquisition/refill.py --state /private/hardhatz-refill lifecycle /private/lifecycle.json

The same queue is used each run; daily usage limits and deduplication survive restarts.
Schedule a recurring cycle only after the runner has secure API credentials, a private durable
state path, verified account access and approved spending caps. Keep existing campaign limits
in place. A full queue should not perform searches or checks solely to increase volume.

## Tests and sources

    python -m unittest discover -s tools/acquisition -p test_refill.py -v

Tests cover dry run, full-queue halt, same-company deduplication, scheduled/opt-out preservation,
daily limits, uncertain POST handling, suppression, source-review gates, actual website generator
output in a temporary folder, and draft-ready transition. They mock API calls, make no purchases
and send no emails.

Official API references:
- https://docs.dataforseo.com/v3/serp/google/maps/live/advanced/
- https://bulko.io/en/kb/api/rest-api-reference/
- https://bulko.io/en/kb/security/acceptable-use-b2b/

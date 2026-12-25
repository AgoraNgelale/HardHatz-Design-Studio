# Preview retirement

The public demo and the paying client's live site are separate. The production exporter in
tools/production/prepare_staging.py first makes a standalone copy of the demo; client-specific
content, domain and live forms are configured in that copy, not in the preview folder.

A retired preview may be removed from the public demo project only after review. Retiring a
preview does not cancel a subscription, remove a CRM contact, erase opt-out history, change a
domain, or delete any actual client site.

## Rules

- Not interested, opted out, or no longer a valid business: eligible after the exit is reviewed.
- No reply: at least 60 days after the last outreach date, with no remaining campaign or conversation.
- Paying client: only after a separate client-owned domain is live and verified.
- Active campaign, open conversation, onboarding, or unknown status: hold.
- Never remove a folder outside assets/previews/<preview_id>. All HTML must still have
  preview-only protections. Masters, shared assets, and production copies are outside the scope.
- An opt-out must be suppressed immediately in the sender and CRM; this tool only handles the demo.
  Do not reuse a retired preview ID in future batches.

## Review, archive, remove

Keep the exit manifest and backup in private, durable storage OUTSIDE this public repository.
Example manifest (synthetic):

~~~json
[
  {
    "prospect_id": "HH-1000",
    "preview_id": "sample-demo",
    "status": "not_interested",
    "active_campaign": false,
    "open_conversation": false,
    "onboarding": false,
    "identity_reviewed": true,
    "exit_reviewed": true,
    "paying_client": false
  }
]
~~~

For no_reply add last_outreach_date (YYYY-MM-DD). For live_client set paying_client,
live_site_verified to true and add live_site_url with the separately hosted, verified HTTPS
client website. All other flags remain explicit; missing flags are a hold, not permission.
The manifest is a current, reviewed snapshot of the pipeline, not evidence on its own.
Confirm it is up to date against GHL, Bulko, and the client-hosting record before every run.

1. Dry run (no files removed):
   python tools/personalization/retire_previews.py /private/exited-prospects.json
2. Review eligible and held entries. Obtain approval for the exact eligible set and its plan token.
3. Archive and remove only that approved set:
   python tools/personalization/retire_previews.py /private/exited-prospects.json --apply APPROVAL_TOKEN --archive-dir /private/hardhatz-archives
4. Review the Git diff, then separately commit and publish the approved removals.
   Existing URLs will stop working only once the removal is deployed. Do not deploy removals
   while a message with the link is scheduled or a prospect is actively reviewing it.

The archive contains a verified copy of every retired folder plus the approval plan.
It is written and checked before any demo directory is removed. No Git operation or deployment
is initiated by the retirement script. A changed folder or plan requires a fresh dry run.

Restore an archived batch without overwriting current previews:
python tools/personalization/retire_previews.py --restore /private/hardhatz-archives/retired-APPROVAL_TOKEN

After restoring, review, commit and publish only the intended demo folders. A restored preview
does not restore outreach permission or remove someone from the suppression list.

## Tests

python -m unittest discover -s tools/personalization -p test_retire_previews.py -v

The test suite uses synthetic temporary demo folders, not the live previews.

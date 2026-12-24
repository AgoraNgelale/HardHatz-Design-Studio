# HardHatz client launch system

This starts only after the business has signed the service agreement, paid, completed onboarding, and authorized the content and domain work. There is no automatic publication from the prospect generator.

## 1. Hosting architecture

Keep GitHub as the private working/source-control system for paid-client changes and the existing public gallery for independent concepts. A paid client's site is its own standalone deployment, not a folder on GitHub Pages. GitHub's [Pages usage terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features) restrict using Pages to run an online business or commercial SaaS.

Recommended initial production host: [KnownHost Basic+ reseller hosting](https://www.knownhost.com/reseller-hosting). The advertised plan supports up to 25 isolated cPanel accounts, 50 GB storage, 2 TB bandwidth, included SSL and daily backups. The posted renewal rate is $19.95/month; the lower advertised $16.96/month assumes a long commitment. Confirm exact month-to-month total and terms at checkout; no purchase is made by this workflow. Start monthly, only after authorization. At 14 paying clients this represents $2,086 MRR before costs; hosting at the posted $19.95 renewal is about $1.43/client/month excluding payment fees, GHL, domain registrations and other expenses. Upgrade when the account/usage limits justify it. WHMCS is unnecessary because billing already runs through HighLevel and Stripe.

Use this host for approved paying-client websites, not cold-email landing pages or mailing infrastructure. Read the [acceptable-use policy](https://www.knownhost.com/acceptable-use-policy?idx=reseller-hosting). Each customer keeps their registrar and email provider. Create a separate cPanel account for each customer; store credentials securely and never in GitHub.

## 2. Extract a standalone staging package

From the repository root:

```sh
python tools/production/prepare_staging.py PREVIEW_ID --out /tmp/client-stage > /tmp/client-stage-report.json
python -m http.server 8080 --directory /tmp/client-stage
```

Use a fresh directory for every run. The exporter isolates one company's site and local shared assets, rewrites shared links to the new web root, checks internal page and asset paths, produces a SHA-256 file manifest, and preserves preview-only noindex, disabled forms, and concept labels. It never changes the master templates or publishes anything. It is not a live website release. Store the output and manifest outside the public repository.

Automated smoke tests run against every proposal with:

```sh
cd tools/production
python -m unittest -v test_prepare_staging.py
```

## 3. Finalize with the client

- Confirm the exact legal/trading name, public phone, contact address or service area, hours, offered services, logo and photo rights, reviews and credentials. Remove unverifiable claims rather than guessing. Confirm whether the company files backflow reports or whether the customer does.
- Convert the approved concept into a production copy in a **private** client-specific location. Replace the illustrative photos or label them accurately. Use the approved logo; only use actual reviews/ratings with permission and evidence.
- Replace proof-of-concept links, source notes, fake-phone modal and local-only request form with the real public phone CTA and an approved client-specific lead form (GHL subaccount), confirmation message, spam protection and privacy notice. Keep demo and actual customer data separate.
- Validate the form in a test contact and test the contractor's actual destination. Use the same consent rules as the client's communications policy; do not enable marketing SMS by default. Do not embed the HardHatz sales onboarding form.
- Add a unique title/description per page, final canonical HTTPS URLs and sitemap, truthful local-business structured data, and useful internal linking. Inventory the old website URLs, preserve any valuable existing paths, and plan exact 301 redirects. Keep staging noindex and protected against public access until the client signs off; robots.txt alone is not access control.
- Run the launch checklist below and obtain approval for the design and exact domain cutover.

## 3a. Connect the client's website form to their own CRM

The agency has a reusable lead intake snapshot named **HardHatz - Website Lead Intake v1**. It contains the Website Service Request form, its custom service-details field, the Website Service Requests pipeline, and the form-submitted workflow that creates a lead and notifies the team inside HighLevel. The isolated template was tested with a synthetic request: the form was accepted, a New Lead card appeared with source Website form, and both workflow actions executed. The template workflow is left in draft.

For each paying client who has approved the CRM setup:

1. From Agency View > Account Snapshots, create a new client sub-account from this snapshot or load it into their approved existing location. Do not use the agency's own sales location or the test template. Verify the client's location ID, business details, time zone and user access. The Starter plan includes three locations total; check the available slots before provisioning and never upgrade without authorization.
2. Open Sites > Forms > Website Service Request in that client's location. Confirm first/last name, phone, email and the service description field. Set a friendly confirmation: "Thanks! We received your request and will be in touch." Add the client's real privacy notice and approved contact/consent language; enable bot protection where appropriate. Match the form to the site's branding. Do not add marketing consent or send automatic texts/emails without approval.
3. In the form editor select Integrate > Embed Code > Inline > Copy embed code. The client-specific code must come from the actual client location, never the template. Use the [supported external form embedding instructions](https://help.gohighlevel.com/support/solutions/articles/155000004524). On the private production staging copy replace the nonfunctional demo form with that inline embed, preserving its surrounding layout and accessible heading. Keep the existing click-to-call CTA with the verified client number. If the site has a restrictive Content Security Policy, permit only the exact required official form iframe/script origins and other needed resources on the approved production copy; never remove the demo safeguards from public prospect previews or loosen them globally. Do not put API keys or webhook secrets in browser code. Use the client's direct form link as an accessible fallback if the embed fails.
4. In Automation, check the copied workflow trigger refers to that client's form, not the source template ID; check its pipeline/stage, internal alert, and intended recipient. Use only approved client staff; avoid notifying unrelated users. For multiple jobs from the same customer, allow repeat form enrollment; prevent duplicates for an existing open lead unless the client requests a different behavior. Publish only in the approved client location. No outbound marketing automation is needed for this baseline.
5. Submit a clearly labeled synthetic enquiry from the client's staged website. Verify the form confirmation, contact fields and source, New Lead card, and workflow execution/notification for the intended recipient. Test the actual destination on mobile and desktop. Do not count a form that only displays successfully as a working lead system. Close/remove the synthetic record and confirm the client's own authorized staff can see requests and move them through New Lead > Contacted > Scheduled > Job completed. Test once more after the approved domain cutover.

No paying-client website has been connected yet; deployment requires the new client's unique form and approval. Keep the snapshot as the reproducible starting point rather than sharing access to the test account.

## 4. Create hosting and connect the domain

1. In WHM, [create an account](https://www.knownhost.com/kb/how-to-create-a-cpanel-account-using-whm/) for the client's exact domain with separate credentials and a small static-site package. Keep private files, manifests and secrets outside the domain document root.
2. Upload only the reviewed production files to that account's document root using cPanel/SFTP. Keep a verified backup and an immutable version of the previous deploy. Stage privately and confirm desktop/mobile, fonts, photos, all paths, redirects, form submissions and phone links before making them public.
3. Ask for delegated access to the client's DNS provider or perform a supervised change with the domain owner. Capture the current authoritative DNS records, web host and relevant TTLs before the cutover. Do not transfer their domain or change nameservers. Do not touch MX, SPF, DKIM, DMARC, verification records, mail/autodiscover, or unrelated subdomains. Where email is hosted elsewhere use the appropriate [remote email routing](https://www.knownhost.com/kb/how-to-configure-email-routing-in-cpanel/).
4. Use the hosting account's actual supplied IP/hostnames to update *only* the agreed apex and www web records. If an old AAAA record points elsewhere, review and adjust just that web record as needed. Keep old hosting active during propagation and confirm SSL issuance, HTTPS, redirect from the noncanonical hostname and DNS from multiple resolvers. The provider says its [included certificates](https://www.knownhost.com/kb/shared-reseller-hosting/#free-ssl-powered-by-lets-encrypt) can take up to 24 hours after DNS points correctly; do not promise an instant switch.
5. Only after final written approval and successful functional checks, remove preview restrictions from the production copy, enable indexing and submit the production sitemap in the client's Search Console. No prospect preview is repurposed or indexed without approval.
6. Verify production contact routing, phone, inbound/outbound business mail, and no error pages or broken redirects. If anything fails, revert the precise web records to the saved prior values and restore previous site files; do not touch email. Keep the old host active until the owner accepts. Log date, domain, deploy version and validation results privately; move the HardHatz opportunity from Website being finalized to Live client only after verified launch.

## Final launch checklist

- [ ] Paid and signed; website and domain changes authorized.
- [ ] Correct company details, real assets/rights, only verified endorsements and claims.
- [ ] Up to agreed page count; existing search URLs retained or redirected.
- [ ] All navigation, mobile menus, responsive views, contact and click-to-call verified.
- [ ] Client-specific GHL lead form creates the correct contact/opportunity and notifies the intended recipient; no demo destinations.
- [ ] Privacy notice and consent language verified; no unapproved tracking or SMS.
- [ ] Each indexable page has distinct title, description, correct canonical and accessible headings; sitemap only contains final domains/URLs.
- [ ] Client approved final version; record current DNS and backup before cutover.
- [ ] Apex/www and TLS tested over the public web; no email disruption.
- [ ] Real test lead received and handled; archive test records.
- [ ] Client notified of launch and handoff; monitor downtime and lead routing.
- [ ] Live client CRM status updated and private release record saved.

### Private operations record for each approved client
Client/contact ID, GHL location ID, approved preview ID and source commit, production repo/host account, domain and DNS provider, current / previous web records, approval dates, form test evidence, production deployment version, date launched, rollback reference. Never put passwords, API keys or customer leads in the record or public repository.

## Maintenance and offboarding

Make approved changes on the private client copy, QA and archive the next version before uploading. Back up website files outside the host; monitor uptime and form delivery. If a client cancels, confirm the final paid service date, stop billing by the agreed next renewal, supply their transferable website files and data on request, and coordinate the domain switch before ending service. Never remove the client's registrar or email access.

# HardHatz master templates

Both masters reuse the latest **A-A Backflow** design (warm limestone, deep green, copper accents, photo-led hero, card grid, process, coverage, FAQ and modal request flow). The original A-A Backflow repository is unchanged.

- **Clearline** — backflow testing, repair and installation.
- **Ironfield** — septic pumping, maintenance and inspections.

Each published folder contains its own HTML, CSS, JavaScript and optimized hero image. Edit independently or regenerate from the editable JSON profile and shared `layout.html`.

## Generate both masters

```sh
python3 build.py
```

## Generate a customized preview

Copy the relevant `business.json` to a new file and update the brand, text and relevant business facts.

```sh
python3 build.py --config company.json --output previews/company/index.html
```

The generator copies missing CSS, script and hero image into the output folder. Replace the hero image with approved company photography as needed. Existing customized CSS, JS and images are preserved. The preview has no tracking, real contact submission or live booking. The demo uses fictional brand data and illustrative images. Add actual contact details, licenses and verified reviews only after checking sources; never use the A-A company identity or testimonials for another business. Connect live forms only after client authorization and integration testing.

## Visual trust and real proof

Each master includes four additional illustrative service photographs in an optimized 2×2 asset at `assets/service-photos.webp`. The three service cards use the first three tiles; the process section uses the fourth. Replace the asset or use independent photo URLs in CSS when adapting to a real contractor. Images are illustrative and not evidence of the company's actual crew or jobs.

The confidence section describes scope, paperwork/results and follow-up. To add a real credential or customer review card, populate `verified_credentials` with objects containing `label`, `detail`, `source_url`; or `verified_reviews` with `excerpt`, `attribution`, `source_url`. The optional proof section renders only when independently verified information is supplied. Never invent testimonials, ratings, license or insurance claims; verify source and permission to reuse the content first.

## Community demo content

The master profiles intentionally include **fictional, clearly labeled** owner stories, ratings, reviews, credentials, service areas, community involvement and sample projects. These render only for their matching fictional master brand with `community_mode: "demo"`. The builder rejects renamed companies in demo mode. For a real prospect set `community_mode: "none"`, remove fictional fields and replace with verified client facts, real photo permission, and source-linked reviews/credentials. The default generic trust and about sections are then restored. Never pass these fictional examples off as real business evidence. The modular community layouts are available in `community.html` and `community-badges.html` for adapting with verified data. Image `assets/community.webp` is illustrative, not proof of real customers or work.


## Button hierarchy and interaction design

- Reserve strongest visual weight for the service request and phone actions. Secondary actions have clear affordances without competing with the main booking button.
- Use specific action labels that match what happens next. A request is not a confirmed appointment. The demo form previews a request only; replace with an authorized live flow when launching.
- Reassurance underneath the main CTA addresses friction without fabricated urgency, guaranteed response times, or claims about pricing. If a live flow ever introduces payment to request, update this microcopy.
- Use strong contrast, touch-friendly targets, keyboard focus indicators, and quick, restrained press/hover feedback. Reduced-motion preferences are respected. These are design hypotheses, not measured conversion lifts; compare actual qualified requests per visit when enough traffic is available.

Design references: [Baymard button design research](https://baymard.com/blog/button-design), [NN/g button states](https://www.nngroup.com/articles/button-states-communicate-interaction/), [NN/g homepage principles](https://www.nngroup.com/articles/homepage-design-principles/), [WCAG 2.2 target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum).


## Copywriting rules for service businesses

The homepage uses short, plain sentences, active voice, direct "we" and "you" language, and a warm local tone. Lead with the customer's reason for visiting (a due notice, a septic problem, or a service check). Explain the work, the cost conversation, and the next step in concrete terms. The goal is roughly a fifth-grade reading level for body copy; necessary terms such as backflow, septic and inspection stay for clarity and search.

When adapting a real client site, get client approval of every service and process claim. Verify how the team schedules, discusses cost, handles changes, cares for property, performs tests, and follows up. Use real owner stories, photos, reviews and places instead of the sample material. Don't promise on-time arrival, a passing test, a fixed price, report submission, or a guarantee unless the client confirms the policy. The sample form sends no request; keep real submissions and response claims disabled until integration is tested.

References: [NN/g About Us user research](https://www.nngroup.com/articles/about-us-information-on-websites/), [NN/g web writing study](https://www.nngroup.com/articles/concise-scannable-and-objective-how-to-write-for-the-web/), [CDC plain language index](https://www.cdc.gov/ccindex/widget.html), [EPA septic care](https://www.epa.gov/septic/how-care-your-septic-system), [LA County backflow program](https://pw.lacounty.gov/core-service-areas/water-resources/waterworks-districts/backflow-prevention/). Water testing and reporting rules vary by local provider.

## Search-ready multi-page sites

Both master sites and all existing prospect previews use a real multi-page structure: a services overview, one page per offered service, About, service area (or business location if only registry evidence exists), FAQs, and contact. All are static HTML and linked from the home cards, header/footer and related-services lists; inner pages use the original design and booking controls without rerunning the splash loader. The batch personalization scripts generate the same structure automatically for new prospects. Each detail page includes the actual source-listed offering, service-specific guidance where available, practical prep steps, FAQs and relevant internal links. For unusual offerings the generator deliberately avoids inventing service scope.

**Preview safety:** Every demo remains `noindex,nofollow` with fake/illustrative material disclosed and inert forms/phone buttons. It is not a client's live site and should not be submitted to a search engine. Do not add location keywords merely for volume or make dozens of thin city pages. For a paid client, use verified service coverage and individually useful local content, real job photos (with permission), client-approved services, real contact information and a tested live booking integration. Check official local authority rules before adding compliance specifics.

### Launch SEO on real client domains only

After the client has approved the standalone website, removed all fictional/preview copy, connected and tested real forms, and supplied verified public business information, use `launch_seo.py` to build a **separate non-deployed** production folder. It generates self-referencing canonical URLs, per-page Open Graph metadata, an XML sitemap and robots.txt, plus appropriate Organization/LocalBusiness and breadcrumb JSON-LD. LocalBusiness is used only with a verified public business address; no residential or fabricated address, review rating or coverage is invented. Example config keys: `site_url`, `business_name`, `client_content_approved: true`, `verified_public_business_info: true`, optional verified `telephone`, `logo`, `sameAs`, `verified_service_areas` and `public_business_address` (streetAddress, addressLocality, addressRegion, postalCode, addressCountry). Run:

```sh
python assets/templates/launch_seo.py /path/to/client-approved-site /path/to/new-production-export --config client-seo.json
```

Before publishing on the real domain, confirm that CSS/JS/images are standalone, every rendered page has unique on-page content, contact details are consistent with the confirmed Google Business Profile, local proof and hours are accurate, mobile performance and form submissions work, and all links return 200. Validate the eligible JSON-LD in Google's Rich Results Test; then submit the production sitemap in Search Console and inspect key URLs. Rankings are not guaranteed. Use a single page for each distinct service intent, and only add location pages if they bring genuinely distinct value.

References: [Google Search Essentials](https://developers.google.com/search/docs/essentials), [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide), [LocalBusiness structured data](https://developers.google.com/search/docs/appearance/structured-data/local-business), [Breadcrumb structured data](https://developers.google.com/search/docs/appearance/structured-data/breadcrumb), [Sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview).

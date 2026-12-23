# Hardhatz reusable website masters

Two standalone fictional master concepts for a scalable preview-first workflow:

- **Clearline**: backflow, with notice/annual test/repair paths.
- **Ironfield**: septic and liquid waste, with residential/commercial/inspection paths.

Each template has a separate directory and can be edited independently. The same generator handles building a static, responsive HTML file from a JSON configuration. No packages, analytics, external fonts, or server are required.

## Generate a preview

Run `python3 build.py` to refresh both fictional master pages.

Copy the matching `business.json` to a new file, update the brand, actual services, coverage, headlines and FAQ using independently verified business information, then generate a new file:
```sh
python3 build.py --config fictional-example.json --output previews/fictional-example/index.html
```

Use each preview only as a clearly labelled **unofficial design concept**, not a live contractor website or affiliation claim. Do not add fabricated certifications, reviews, job volumes or operating hours. Replace illustrative graphics with authorized business photos when appropriate. Verify the business's actual contact information, services, licenses and reporting process. Leave the form in demo mode: it validates input locally but does not transmit or persist any information. Do not put private prospect lists, private mailing addresses, credentials or real leads in this public repository. Production lead intake (including GHL) must be configured and tested separately after the client approves.

## Existing design library

The interaction pattern is based on the Hardhatz vault's HyperUI button, numbered-features and split-form assets and PatternCraft background treatment (MIT); this implementation is dependency-free, with original vector artwork and a shared CSS layout adapted into two palettes.

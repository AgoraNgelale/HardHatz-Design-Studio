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

# HardHatz Design Studio

A curated gallery of website concepts and reusable templates from HardHatz Web Design.

**Gallery:** https://agorangelale.github.io/HardHatz-Design-Studio/

## Projects

| Concept | Live preview | Source |
|---|---|---|
| A-A Backflow | [Preview](https://agorangelale.github.io/A-A-backflow/) | [Repository](https://github.com/AgoraNgelale/A-A-backflow) |

Individual client concepts live in separate repositories and deploy independently. The fictional master templates below live in this gallery so they can be reused quickly.

## Master templates

- [Backflow master](https://agorangelale.github.io/HardHatz-Design-Studio/assets/templates/backflow/)
- [Septic/liquid waste master](https://agorangelale.github.io/HardHatz-Design-Studio/assets/templates/septic/)
- [Master template configuration and generator](assets/templates/README.md)

## Add a project

1. Create a separate repository for the concept and enable GitHub Pages.
2. Add the concept details to `projects.json`, using the existing entry as a template.
3. Add a preview image to `assets/` if desired.
4. Commit to `main`; GitHub Actions redeploys the gallery.

## Deploy

In Settings → Pages, select GitHub Actions. Push to `main` or run the deployment workflow manually.

Client concepts are independent, unofficial demonstrations. Do not collect customer information or represent a prospect as a client without their authorization.

## Paying-client website launch

See the [client launch system](tools/production/README.md) for standalone staging exports, isolated production hosting, DNS cutover, verification and rollback. Prospect demos remain preview-only.

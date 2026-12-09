# VeriClaim Part 1: repository inspection

This note records the formats and names found in the supplied demonstration data before implementation.

## Sample dossier

`data/sample-claim/` contains:

- `claim.json`: UTF-8 JSON claim form.
- `repair-estimate.txt`: UTF-8 plain text estimate (the attachment list calls it `pdf`, but the file itself is text).
- `damage-left-side.svg`, `damage-front-bumper.svg`, and `damage-rear-view.svg`: SVG vector images, each 1200 × 700 pixels with a title and description.
- `expected-evidence-store.json`: a reference output, not an incoming claim form.

The claim form identifies the claim as `CLM-DEMO-001`. Its observed fields are `claim_id`, `domain`, `declared_at`, `incident.date`, `incident.location`, `incident.description`, `incident.estimated_amount_eur`, `policy.policy_id`, `policy.coverage`, `policy.deductible_eur`, and `attachments` (with `type` and `path` per attachment).

The estimate contains a reference, vehicle, repair zone, stated total (`Montant total TTC: 1850 EUR`), and estimate date. It does not list repair line items, so the extractor must not invent them.

## EvidenceStore contract

The authoritative contract is `contracts/evidence-store.schema.json` (JSON Schema 2020-12). The top-level required fields are `claim_id`, `domain`, `evidences`, `fraud`, and `consistency`. `domain` must be `auto`. Each evidence requires `evidence_id`, `source_type`, `claim`, and `confidence`; evidence IDs match `^ev-[a-z0-9-]+$`, source types are `form`, `image`, `pdf`, `audio`, or `contract`, and confidence is from 0 through 1. `source_ref` and object-valued `attributes` are optional in the schema, but this implementation supplies both for traceability. Fraud requires a bounded numeric `score` and string-array `signals`. Consistency requires status `consistent`, `ambiguous`, or `inconsistent`, plus string-array `issues`. The schema has no top-level fields for extractor status, missing files, or locators; these are preserved in evidence `attributes` and `source_ref`.

The form's `claim_id` is the claim identifier. If it cannot be read, intake falls back to the dossier folder name.

## Implementation implications

The sample's “PDF” attachment is actually `.txt`, and its images are SVG rather than raster formats. Intake therefore validates PDF signatures, UTF-8 text, raster images, and well-formed SVG separately. The schema has no `text` source type, so text-estimate evidence uses the allowed `pdf` source type while retaining the `.txt` filename and line locator in its reference. If no YOLO checkpoint is configured, the sample's SVG images use a low-confidence parser for explicit red vector marks; these are reported as candidate regions, not confirmed damage.

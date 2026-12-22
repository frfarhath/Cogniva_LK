# Cogniva LK — Grade 6 Retrieval Benchmark Verification Report

## Outcome

- 45 cases retained: 15 Science, 15 Geography, 15 History.
- Every retained case was checked against the cited physical page(s) of its corresponding original PDF.
- Three redundant page references were removed to make the gold relevant-page sets minimal: `SCI-002`, `HIS-002`, and `HIS-015`.
- No case was removed because all 45 had direct textbook support in the audited page content.
- The JSON case shape matches the structure supplied for this task: each `relevant` item contains only `page_number`.

## Exact document mapping

| document_key | Source PDF filename |
|---|---|
| `science` | `science G-6 E.pdf` |
| `geography` | `geo G-6 E.pdf` |
| `history` | `History G6 (E).pdf` |

`document_key` is the stable benchmark-side identifier. It unambiguously maps each case to one of the three source filenames. The actual Cogniva knowledge-base document UUID/ID was not present in the supplied files or conversation artifacts, so no database identifier has been fabricated. Before execution, create or confirm a three-entry mapping from these keys to Cogniva's actual document IDs.

## Physical PDF page counts and printed-page offsets

| Subject | Source PDF | Physical pages (local PDF parsers) | Printed page calculation |
|---|---|---:|---|
| Science | `science G-6 E.pdf` | 190 | physical PDF page − 14 |
| Geography | `geo G-6 E.pdf` | 75 | physical PDF page − 12 |
| History | `History G6 (E).pdf` | 64 | physical PDF page − 8 |

**Science count discrepancy:** PyMuPDF and pypdf both report 190 physical pages for the uploaded Science PDF. The Files page reader reports 189 pages. The Science relevant pages used by this benchmark are between 19 and 176, so none is on the disputed final page. Use the original PDF's physical page sequence for the gold labels and check that Cogniva ingested the same exact file/version.

## Chapter coverage

### Science — 15 cases

- Wonders of the Living World: 1
- Wonders of the Living World; Food Related Interactions: 1
- Things Around Us: 3
- Water as a Natural Resource: 2
- Energy in Day to Day Life: 1
- Light and Vision: 1
- Sound and Hearing: 1
- Magnets: 1
- Electricity for a Comfortable Life: 1
- Heat and Its Effects: 1
- Food Related Interactions: 1
- Weather and Climate: 1

**Difficulty:** easy: 5, medium: 5, challenging: 5

**Question types:** factual: 4, semantic: 3, keyword: 3, conceptual: 5

### Geography — 15 cases

- The School and its Immediate Surroundings: 6
- Nature of the Land in the Immediate Surroundings of the House: 4
- Good Maintenance of the Immediate Surroundings of Your Home: 3
- Location of Sri Lanka: 2

**Difficulty:** easy: 5, medium: 5, challenging: 5

**Question types:** factual: 4, visual/structural: 1, keyword: 3, semantic: 3, conceptual: 2, visual/factual: 1, visual/comparative: 1

### History — 15 cases

- Defining History: 3
- Ancient Man: 4
- Ancient Civilizations in the World: 2
- Settlements in Sri Lanka: 2
- Our Brave Kings — King Devanampiyathissa: 1
- Our Brave Kings — King Dutugemunu: 1
- Our Brave Kings — King Valagamba: 1
- Our Brave Kings — King Mahasen: 1

**Difficulty:** easy: 5, medium: 5, challenging: 5

**Question types:** factual: 5, semantic: 5, keyword: 3, conceptual: 2

## Verification and relevant-page policy

1. Opened the three uploaded source PDFs and confirmed their physical page counts with two local PDF parsers.
2. Read the cited pages from the local original PDFs and compared the question, expected answer and evidence excerpt with the page text.
3. For diagram/map-based cases, checked the corresponding page content and extracted figure/map labels; these are marked by their question type and/or evidence wording.
4. Physical page numbering is one-based: the first page in the PDF is page 1. Printed textbook page numbering is derived independently for each textbook and appears in the CSV and answer key only.
5. Relevant pages are intended to be the minimal set of pages sufficient to support the expected answer. Redundant references were removed from `SCI-002`, `HIS-002`, and `HIS-015`.
6. The JSON keeps `relevant` entries in the exact `{ "page_number": integer }` shape specified by the user.

## API compatibility and integration

The JSON is a top-level array of case objects using the exact field names and relevant-page object shape from the user's example. No additional fields such as printed page numbers or question-type tags are placed inside the JSON case objects, reducing the risk of strict-schema rejection.

The Cogniva retrieval evaluation API's actual request schema was not supplied. Therefore compatibility with its endpoint cannot be guaranteed beyond matching the provided case structure. In particular, confirm whether the endpoint expects a top-level array or a wrapper object, whether it requires `document_id` instead of `document_key`, and whether its page metadata is one-based or zero-based. Do not silently convert physical PDF page numbers: if Cogniva stores zero-based indices, convert at the adapter boundary (stored_index = physical_page_number - 1), not in this gold dataset.

Recommended explicit runtime mapping:

```python
DOCUMENT_KEY_TO_ID = {
    "science": "<Cogniva document ID for science G-6 E.pdf>",
    "geography": "<Cogniva document ID for geo G-6 E.pdf>",
    "history": "<Cogniva document ID for History G6 (E).pdf>",
}
```

Replace the placeholders with IDs read from Cogniva's own knowledge-base/document table. These are deliberately placeholders, not invented identifiers.

## Distribution

- Total: 45 cases.
- Science: 15; Geography: 15; History: 15.
- Each subject: 5 easy, 5 medium, 5 challenging.

## Limitations

- This is a curated benchmark, not a statistically representative sample of every page or topic in the three books.
- Visual/diagram cases depend on Cogniva's ability to retrieve text extracted from the visual or otherwise index the page's visual content.
- The benchmark's source mapping is filename/key-level. Actual Cogniva database IDs must be inserted from the knowledge base before evaluation.
- Exact endpoint-level compatibility cannot be certified without Cogniva's retrieval evaluation API schema or a sample request/response.

## Final verification checklist — unresolved items

- [x] All 45 questions have direct support in their cited source page(s).
- [x] All cited physical page numbers are within the physical page count of their source PDF.
- [x] Printed textbook page numbers are calculated with subject-specific offsets and are recorded separately.
- [x] The three document keys map unambiguously to the three exact PDF filenames.
- [ ] **Cogniva document UUIDs:** not supplied; must be mapped from the live knowledge base.
- [ ] **Cogniva endpoint schema:** not supplied; top-level array/wrapper and required document-ID field must be confirmed against the API.
- [ ] **Science PDF page-count discrepancy:** local PDF parsers report 190 pages; the Files reader reports 189. No current gold page reference falls on the disputed final page, but confirm the ingested file/version.
- [ ] **Zero-based vs one-based stored page metadata:** not supplied; verify in Cogniva before scoring.

No question or cited page remains unsupported by the inspected source content. The unresolved checklist items concern ingestion/API integration and the Science PDF count discrepancy, not an unverified gold-answer claim.

## Deliverables

- `benchmark_dataset.json` — API-shaped machine-readable cases.
- `benchmark_dataset.csv` — human-readable cases with physical and printed page columns, source filenames and question types.
- `benchmark_answer_key.md` — answers, evidence, exact source filenames and page references.
- `benchmark_dataset_report.md` — coverage, methodology, validation, integration cautions and unresolved checklist.

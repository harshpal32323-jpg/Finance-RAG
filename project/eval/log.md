# Project log: Finance RAG over Aditya Birla Capital annual reports

Dates are IST and approximate. They come from timestamps on files shared during the build, so they show when work was shared, not hours worked.

## Timeline

| When | What |
|---|---|
| Oct 14, about 12:00 | Project start: environment, API key, PDF inspection |
| Oct 14 to 16 | Page text cached, two-column fix, cleaning, tagging, chunking (7,349 chunks), three embedding indexes, first Streamlit app. App running by Oct 16, 11:05. |
| Oct 16 to 17 | Evaluation tooling and the first 9 questions. First retrieval comparison on Oct 17, 16:28. |
| Oct 17 to 21 | No files shared. Question set grew to 19. Hybrid (keyword + vector) retriever added: `retriever.py` went from 116 to 267 lines between 11:05 and 11:35 on Oct 21. |
| Oct 21 | Retriever frozen (`eval/FREEZE.md`). Held-out test questions `q21` to `q31` written. Citation bug found and fixed (`CITE` pattern had been overwritten). |
| Oct 21 to 22 | Batch 2 (`q32` to `q37`) written. 36-question retrieval evaluation for both models. Diagnostic: gold page retrieved for 27 of 36, answer text in context for 23. Page completion added in the generator; answer text in context rose to 28 (pre-set threshold 26). |
| Oct 22, from 09:22 | Answer generation began (free-tier quota limited). 29 answers by 16:09. |
| Oct 23, 04:49 | All 36 answers generated. |
| Oct 23, morning | Held-out and dev answers graded by hand. Grades re-checked against the rubric: 4 held-out and 8 dev grades changed (recorded in `eval/audit_log.md`). Type labels fixed, final retrieval tables produced. |
| Oct 23, about 11:30 | Final answer-quality tables and the retrieval-versus-generation cross-tab produced. README filled. |

## Measured compute time

| Job | Time |
|---|---|
| MiniLM index (run twice) | 620 s and 1,003 s |
| bge-small index | 1,936 s (about 32 min) |
| bge-base index | 3,818 s (about 64 min) |
| Retrieval evaluation, 36 questions | about 1 minute per configuration |

## Decisions

| Decision | Why |
|---|---|
| Tables kept as line-preserving text, with the page header repeated in every chunk | `pdfplumber` table extraction dropped row labels on these reports |
| Standalone and consolidated pages tagged by the page range of each audit report | Keyword tagging was noisy |
| Citations use the PDF page number | Matches the page a reader sees when opening the file |
| FY25 means 2024-25 | The reports' own column headings |
| `q07` dropped | Ambiguous: FY25 and FY26 described the same programme |
| Embedding model: `bge-small` | Pre-registered rule: ship it unless `bge-base` leads on test context recall by 2 questions. Both scored 0.82. |
| Page completion (4 pages) adopted | Pre-set rule: adopt if answer text in context rose from 23 to 26 or more. It rose to 28. Decided after seeing test results. |
| Gemini query rewriting implemented but not evaluated | Free-tier quota |
| No re-index after the freeze | Keeps the model comparison fair and saves about 1.7 hours of CPU |

## Gemini answer generation log

Models were switched when a daily quota ran out. Each answer stores the model that produced it.

| Model | Questions | Answers | Stopped because |
|---|---|---|---|
| `gemini-3.8-flash` | `q01` to `q06`, `q08` | 7 | 429 quota at `q09` |
| `gemini-3.5-flash` | `q09` to `q14` | 6 | 429 quota at `q15` |
| `gemini-3.6-flash` | `q15` to `q17` | 3 | 503 UNAVAILABLE at `q18` (temporary; re-run) |
| `gemini-3.1-flash-lite` | `q18` to `q37` | 20 | 503 UNAVAILABLE at `q35` (temporary; re-run), then completed |

Notes:

- The `q18` attribution is inferred from the per-model counts in the report.
- All 17 held-out answers (`q21` to `q37`) came from `gemini-3.1-flash-lite`.
- `gemini-3.6-flash` ignores the `temperature` setting.
- Answers are cached on disk, keyed by model and prompt, so re-reading them costs no quota.

## Automatic checks on the 36 answers (before grading)

| Check | Result |
|---|---|
| Answer contains a citation | 33 of 36 |
| All citations point at excerpts that were in the context | 36 of 36 |
| Cites a gold page | 25 of 36 (lenient for comparison questions: counts a question if any one gold page is cited) |
| Answer text recorded as in the context | 11 yes, 1 no (the 12 answers generated after that field was added) |

## Known issues

- Statement totals on a named basis are not retrieved (`q03`, `q13`, `q14`, `q33`).
- Name lookups with generic wording are missed (`q02`).
- Six pages have doubled-letter headings that were not repaired.
- FY24 standalone profit differs between the FY24 and FY25 reports, probably because of a merger. Not yet confirmed.
- `step2_chunk.py` contains a pasted copy of the column-fix code after the sample printout (from the line `# step 2b` to the end). Remove it; do not change anything above it. The `I`/`H` rupee-sign fix is applied when the answer context is built, not in the indexed chunks.

## Graded results (36 answers, bge-small, hybrid + expansion + page completion)

| Set | n | correct | partial | wrong | abstained |
|---|---|---|---|---|---|
| dev | 19 | 11 | 2 | 0 | 6 |
| held-out (test + test2) | 17 | 13 | 1 | 2 | 1 |
| all | 36 | 24 | 3 | 2 | 7 |

| | n | correct | partial | wrong | abstained |
|---|---|---|---|---|---|
| gold page retrieved | 27 | 23 | 3 | 1 | 0 |
| gold page not retrieved | 9 | 1 | 0 | 1 | 7 |

Final retrieval (hit@5 / context recall, all 36): bge-small vector-only 0.44 / 0.46, hybrid 0.72 / 0.73, hybrid + expansion 0.69 / 0.73; bge-base vector-only 0.42 / 0.44, hybrid 0.75 / 0.74, hybrid + expansion 0.75 / 0.74.

## Open items

1. Add a screenshot or GIF of the app to the README.
2. Fill in the freeze date in the README (from `eval/FREEZE.md`).
3. Confirm the standalone restatement in the notes of the FY25 report.
4. Clean up: `.gitignore`, unused dependencies, the stray code in `step2_chunk.py`.
5. Optional: a second person grades a sample of about 8 answers.

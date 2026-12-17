# Finance RAG: question answering over Aditya Birla Capital annual reports

A retrieval-augmented question-answering app over three annual reports of Aditya Birla Capital Limited (FY2023-24, FY2024-25 and FY2025-26, about 1,650 pages in total). You ask a question in plain English, optionally pin the fiscal years and the standalone or consolidated basis, and get an answer with PDF page citations you can check against the source.

> The reports are public documents. This is a portfolio project, not financial advice. Check every figure against the cited page before relying on it.

![The app answering "What was the consolidated profit after tax in FY25?" with a page citation](src.docs_app.png)

## What it does

- Answers questions with citations to PDF page numbers. Every citation is checked in code against the excerpts that were actually sent to the model.
- Handles fiscal years (`FY25`, `FY 2024-25`, `as at 31 March 2025`) and the standalone versus consolidated distinction. If a question names neither basis, both are searched and labelled.
- Supports follow-up questions ("and for FY24?", "what about standalone?").
- Shows the retrieved excerpts under each answer, marked as cited or not cited.
- Says so when the retrieved text does not contain the answer, instead of guessing.

## Architecture

Offline pipeline (run once):

```mermaid
flowchart LR
    A[3 annual report PDFs] --> B[Parse pages<br/>pdfplumber]
    B --> C[Clean text and fix<br/>two-column pages]
    C --> D[Chunk and tag<br/>year, basis, page, unit]
    D --> E[Local embeddings<br/>bge-small]
    E --> F[(ChromaDB)]
    D --> G[chunks.jsonl<br/>keyword index]
```

Online pipeline (every question):

```mermaid
flowchart LR
    Q[Question + filters] --> R[Rewrite follow-up<br/>Gemini]
    R --> S[Detect fiscal year<br/>and basis]
    S --> V[Vector search<br/>ChromaDB]
    S --> K[Keyword search<br/>BM25-style]
    V --> U[Reciprocal-rank fusion]
    K --> U
    U --> X[Add previous page for<br/>Contd. tables]
    X --> P[Complete the 4 best pages]
    P --> M[Gemini Flash answers<br/>with numbered excerpts]
    M --> C2[Verify citations]
    C2 --> UI[Streamlit UI]
```

## Stack

| Part | Choice |
|---|---|
| Language and tooling | Python 3.12, uv |
| PDF parsing | pdfplumber, pypdf |
| Orchestration | LangChain |
| Vector store | ChromaDB (persistent, local) |
| Embeddings | Local sentence-transformers: `BAAI/bge-small-en-v1.5` (shipped), `BAAI/bge-base-en-v1.5` (compared) |
| LLM | Gemini Flash family, free tier (see "Answer quality" for the exact models used) |
| App | Streamlit |

Only the Gemini calls leave your machine. Embedding, search and evaluation of retrieval run locally.

## Data processing

- **The PDFs are text PDFs.** No OCR was needed. A handful of cover and divider pages have almost no text and are skipped.
- **Tables are kept as line-preserving text, not rebuilt as grids.** `pdfplumber`'s table extraction dropped the row labels on these reports, while plain text extraction keeps each row (`label  current-year  previous-year`) on one line. Each table chunk repeats the page's first six lines (title, unit, column dates) so a row of numbers always travels with its column meaning.
- **Two-column pages are re-extracted** left column first, then right column, for narrative pages (board report, governance, management discussion). Number-heavy pages are excluded because splitting a table in half separates labels from numbers.
- **Text clean-up.** The rupee sign appears in the PDFs as a backtick, `J`, `I` or `H`. The chunking step normalises the backtick and the `(J Crore)` form, and repairs stray spaces in numbers (`1 ,004`). The `I` and `H` forms are still present in the indexed text and are normalised when the context is built for the model, so the model and the excerpt panel see the rupee sign. Six pages have doubled-letter headings (`AAddiittyyaa`); body text on those pages is unaffected and they are left as they are.
- **Standalone and consolidated pages are tagged by page range**, found automatically from the start of each audit report (standalone statements start at PDF pages 206, 230 and 244; consolidated at 302, 402 and 426). Pages outside the statements use a keyword tag.
- **Chunking.** 7,349 chunks in total (2,058 / 2,586 / 2,705 per report). Narrative text uses 800-character chunks with 120 characters of overlap. Table pages use 500-character bodies plus the repeated header. Every chunk stores fiscal year, PDF page, printed page label, section, basis, unit and chunk type.
- **Citations use PDF page numbers** (the position in the file). The printed page label is stored too and is offset by two in these reports.

## Retrieval

- **Filters.** Fiscal year and basis are metadata filters inside the vector search, not post-filters. Years and basis named in the question override the sidebar.
- **Hybrid search.** The vector ranking is fused with a BM25-style keyword ranking by reciprocal-rank fusion. Exact labels and names are strong in the keyword search, and paraphrases are strong in the vector search.
- **Previous-page expansion.** When a retrieved table chunk is marked "(Contd.)", the previous page is added, because a statement's main totals usually sit on its first page.
- **Page completion (generator side).** A table is often split across several chunks and retrieval returns only one of them. For the four best retrieved pages the other chunks of the same page are added before generation.
- **Optional query rewriting.** Gemini can rewrite the question into the vocabulary of the reports before the vector search. It is implemented and can be switched on in the sidebar, but it is **not evaluated** (see Limitations).

The hybrid constants (`RRF_K = 60`, `UNSPECIFIED_WEIGHT = 1.25`, `BIGRAM_WEIGHT = 4.0`, `NARRATIVE_K_NO_BASIS = 5`) were chosen while looking at the development questions. They are listed at the top of `retriever.py`.

## Answer generation

The model receives numbered excerpts, each labelled with fiscal year, basis and PDF page, and must cite excerpt numbers for every factual sentence, copy numbers exactly with their unit, read column headings before choosing a figure, never mix standalone and consolidated, and say plainly when the excerpts do not contain the answer. The code parses the citations and flags any number that was not in the context.

## Evaluation

### Question set and protocol

36 hand-written questions with the gold evidence checked against the PDFs:

| Set | Questions | Written |
|---|---|---|
| dev | 19 | while building the retriever |
| test (batch 1) | 11 | after the retriever was frozen |
| test2 (batch 2) | 6 (3 basis, 3 comparison) | after batch 1 was scored, before any retrieval was run on them |

Each question has a gold list of (fiscal year, PDF page) pairs and an evidence string that the validator checks against the page text. Gold pages of the same fiscal year are alternatives (any one counts). A question dropped as ambiguous and every gold change is recorded in `eval/audit_log.md`.

The retriever, its constants and `chunks.jsonl` were frozen before the test questions were written. Their fingerprints are in `eval/FREEZE.md`: TODO: add the freeze date. The model choice rule was written down before the test results: ship `bge_small` unless `bge_base` leads on test context recall by at least 2 questions.

Metrics: **hit@k** (a gold page is among the top k chunks), **MRR**, and **context recall** (the share of required fiscal years for which a gold page is anywhere in the retrieved context). Context recall is the most relevant for answers, because the model sees the whole retrieved context, not just the top 5.

### Retrieval results (hybrid search with previous-page expansion)

| Model | Set | hit@5 | hit@10 | MRR | context recall |
|---|---|---|---|---|---|
| bge-small | dev (19) | 0.63 | 0.68 | 0.46 | 0.68 |
| bge-small | test (11) | 0.73 | 0.82 | 0.50 | 0.82 |
| bge-small | test2 (6) | 0.83 | 0.83 | 0.41 | 0.72 |
| bge-small | all (36) | 0.69 | 0.75 | 0.46 | 0.73 |
| bge-base | dev (19) | 0.74 | 0.74 | 0.50 | 0.74 |
| bge-base | test (11) | 0.73 | 0.82 | 0.49 | 0.82 |
| bge-base | test2 (6) | 0.83 | 0.83 | 0.47 | 0.61 |
| bge-base | all (36) | 0.75 | 0.78 | 0.49 | 0.74 |

These are the final numbers on all 36 questions (validated, no warnings), after the question types were corrected.

hit@5 by question type, all 36 questions (hybrid + expansion):

| Model | basis (8) | comparison (7) | table (10) | text (11) |
|---|---|---|---|---|
| bge-small | 0.50 | 0.86 | 1.00 | 0.45 |
| bge-base | 0.50 | 1.00 | 1.00 | 0.55 |
| bge-small, vector only | 0.25 | 0.86 | 0.60 | 0.18 |
| bge-base, vector only | 0.25 | 0.71 | 0.40 | 0.36 |

Table and comparison questions are retrieved well. Questions on a named basis and narrative text questions are the weak spots.

**Ablation: vector-only, hybrid, and hybrid with previous-page expansion (hit@5 / context recall):**

| Model | Configuration | dev (19) | test (11) | test2 (6) | all (36) |
|---|---|---|---|---|---|
| bge-small | vector only | 0.42 / 0.42 | 0.36 / 0.45 | 0.67 / 0.61 | 0.44 / 0.46 |
| bge-small | hybrid | 0.68 / 0.68 | 0.73 / 0.82 | 0.83 / 0.72 | 0.72 / 0.73 |
| bge-small | hybrid + expansion | 0.63 / 0.68 | 0.73 / 0.82 | 0.83 / 0.72 | 0.69 / 0.73 |
| bge-base | vector only | 0.42 / 0.47 | 0.27 / 0.27 | 0.67 / 0.61 | 0.42 / 0.44 |
| bge-base | hybrid | 0.74 / 0.74 | 0.73 / 0.82 | 0.83 / 0.61 | 0.75 / 0.74 |
| bge-base | hybrid + expansion | 0.74 / 0.74 | 0.73 / 0.82 | 0.83 / 0.61 | 0.75 / 0.74 |

Hybrid search is the main gain. On the 11 held-out batch-1 questions hit@5 rose from 0.36 to 0.73 for bge-small and from 0.27 to 0.73 for bge-base; on the 6 batch-2 questions the gain is one question (0.67 to 0.83). Over all 36 questions it is 9 more questions for bge-small and 12 more for bge-base. The previous-page expansion is neutral on these metrics (it moves one dev question out of the top 5 for bge-small) and is kept because it fixes a failure seen in the app, where a statement's profit total sits on the page before the continuation page.

Per-question retrieval time was between 0.3 and 0.9 seconds for both models. It varied from run to run, so the indexing time is the more stable cost comparison.

### Embedding model comparison

| | bge-small | bge-base |
|---|---|---|
| Embedding dimension | 384 | 768 |
| Token limit | 512 | 512 |
| Chunks truncated | 0 | 0 |
| Indexing time (7,349 chunks, CPU) | 32 min | 64 min |
| Test context recall | 0.82 | 0.82 |

`all-MiniLM-L6-v2` was tried first and truncated 329 chunks (4.5%) at its 256-token limit, so it was dropped from the comparison. `bge-small` is shipped: equal held-out recall at half the indexing time and lower query latency.

### Answer quality

Answers were generated for all 36 questions with the shipped retrieval settings and graded by hand against the PDF pages, in four categories: correct, partial, wrong (a confident incorrect answer) and abstained (the answer says the excerpts do not contain the information).

| Set | n | correct | partial | wrong | abstained |
|---|---|---|---|---|---|
| dev | 19 | 11 | 2 | 0 | 6 |
| test (batch 1) | 11 | 10 | 0 | 1 | 0 |
| test2 (batch 2) | 6 | 3 | 1 | 1 | 1 |
| **held-out total** | **17** | **13** | **1** | **2** | **1** |
| all | 36 | 24 | 3 | 2 | 7 |

13 of 17 held-out answers are correct (76%); with 17 questions the plausible range is roughly 53% to 90%.

By question type (all 36):

| Type | n | correct | partial | wrong | abstained |
|---|---|---|---|---|---|
| table | 10 | 10 | 0 | 0 | 0 |
| comparison | 7 | 5 | 0 | 1 | 1 |
| text | 11 | 6 | 2 | 1 | 2 |
| basis | 8 | 3 | 1 | 0 | 4 |

Every confident error is rare and has a visible cause. `q21` returned a different loan-book figure from another page after retrieval missed the highlights page. `q37` attached a comparative column to the wrong fiscal year and invented a "restatement" to explain it. The three partial answers (`q10`, `q11`, `q32`) lead with the figure from the financial statements and give the headline figure the question was after only second, because these reports show both a headline and a statement version of profit, revenue and income.

Grading rules: an answer that states the excerpts do not contain the information is "abstained", even if it offers related figures. Two conflicting figures in one answer count as "partial". A confident incorrect answer is "wrong". Grades were reviewed against the expected notes after a first pass; the changes are recorded in `eval/audit_log.md`.

Gemini models used (see `log.md`): `gemini-3.8-flash` (7 answers), `gemini-3.5-flash` (6), `gemini-3.6-flash` (3) and `gemini-3.1-flash-lite` (20). The 17 held-out answers (`q21` to `q37`) were all generated by `gemini-3.1-flash-lite`, so they describe a Flash-Lite model. Models were switched when a daily free-tier quota ran out, so model and question are mixed in the dev set and **the run says nothing about differences between models**. `gemini-3.6-flash` ignores the `temperature` setting.

Automatic checks before grading (all 36 answers): 33 contain a citation, all 36 citations point at excerpts that were in the context, and 25 cite a gold page. The last figure is lenient for comparison questions, because it counts a question as soon as any one of its gold pages is cited, so the graded results are the ones to rely on.

### Finding the right page versus giving the model the right text

For 27 of 36 questions the gold page was retrieved, but the answer text was in the context for only 23. In the missing cases a table had been split across chunks and retrieval had returned the wrong chunk of the right page. Completing the four best pages in the generator raised the count to 28 (the pre-set threshold for adopting it was 26). This change was designed after seeing the test results and is reported separately from the pre-registered retrieval numbers.

Retrieval is what drives answer quality, and the system mostly refuses when it fails:

| | n | correct | partial | wrong | abstained |
|---|---|---|---|---|---|
| gold page retrieved | 27 | 23 | 3 | 1 | 0 |
| gold page not retrieved | 9 | 1 | 0 | 1 | 7 |

When the right page was retrieved, 23 of 27 answers (85%) were correct and none abstained. When it was not, 7 of 9 abstained, one was answered correctly from another page that states the same fact, and one was a confident wrong answer. So a retrieval miss usually produces a safe refusal, but not always.

## Limitations and known failures

- **Statement totals on a named basis fail.** Questions such as "total assets on a standalone basis" retrieve narrative pages instead of the statement page (4 of the 8 basis questions miss at hit@5 for both models, and 4 of the 8 basis answers were abstentions).
- **Name lookups with generic wording** ("Explain what Srijan is according to the annual report") are missed: the generic words outweigh the rare name in the keyword score. Gemini query rewriting is meant to help here but is not evaluated.
- **Standalone figures across years may not be comparable.** The FY24 report and the FY25 report show different FY24 standalone profits, probably because of a merger: the FY25 report's "standalone" table shows loans of about ₹1,03,916 crore at March 2024, which only fits a standalone figure that includes the merged finance subsidiary. TODO: confirm in the notes of the FY25 report. The app quotes each year from its own report.
- **The held-out set is small** (17 questions in total), so every rate has wide uncertainty. For example, 9 of 11 is compatible with a true rate from about 52% to 95%.
- **Batch 1 of the test set leans towards text and table questions** (5 text, 4 table, 1 basis, 1 comparison), which is why batch 2 was added.
- **The retriever was tuned on the development questions**, and page completion was added after the test results were seen.
- **Headline versus statement figures.** "Profit after tax", "revenue" and "total income" each exist in a headline version (highlights and management discussion, after minority interest and excluding one-offs) and a statement version. The system returns whichever it finds first, often both, so some answers lead with a different valid figure than the one a user may expect (`q10`, `q11`, `q32`, `q37`).
- **Multi-year answers can attach a comparative column to the wrong year** (`q37`).
- **Answers sometimes add unrequested related figures** (for example `q06`), which does not make them wrong but makes them longer than needed.
- **The held-out answers came from a single Flash-Lite model**, and the dev answers from three regular Flash models, so the answer-quality numbers describe those models and say nothing about differences between them.
- **Grading was done by one person**, the author of the questions.
- **Free-tier quotas** limited the answer-quality run. `gemini-3.6-flash` ignores the `temperature` setting.
- Six pages have doubled-letter headings that were not repaired.

## Reproduce

```powershell
uv sync
# put the three report PDFs in ../data (one level above this folder)
# .env: GOOGLE_API_KEY=...  and  GEMINI_MODEL=<a Gemini Flash model id>

uv run python step1b_probe.py          # extract and cache page text
uv run python step2b_columns.py        # two-column fix
uv run python -X utf8 step2_chunk.py   # clean, tag and chunk -> index_data/chunks.jsonl
uv run python step3_index.py bge_small # embed and index (about 32 minutes on CPU)

uv run streamlit run app.py
```

Evaluation:

```powershell
uv run python step7_validate.py
uv run python step7_retrieval_eval.py bge_small adj      # add "semantic" for vector-only
uv run python step7_compare.py
uv run python step7_answers.py generate bge_small        # needs Gemini quota
uv run python step7_answers.py grade bge_small
uv run python step7_report.py bge_small
```

## Repository layout

```
app.py                     Streamlit app
src/project/retriever.py   hybrid retrieval (frozen for the evaluation)
src/project/rewriter.py    optional Gemini query rewriting
src/project/llm.py         cached Gemini calls
src/generator.py           context building, page completion, citation checks
src/condense.py            follow-up question rewriting
step1*.py, step2*.py       PDF inspection, cleaning, chunking
step3_index.py             embeddings and ChromaDB
step7_*.py                 evaluation tools
eval/                      questions, audit log, freeze record, results, graded answers
```

## Future work

- Chunk whole tables so a statement is never split (needs a re-index).
- Evaluate Gemini query rewriting and rare-word weighting in the keyword score.
- A larger and more balanced held-out set, graded by more than one person.
- A reranker, and a deployed demo.

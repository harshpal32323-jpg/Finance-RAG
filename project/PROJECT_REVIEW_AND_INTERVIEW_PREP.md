# Project review and interview preparation

Reviewed: 23 October 2026

This review is based on the checked-in project files and the evaluation notes. The
evaluation-question validator completed with **36 questions and 0 warnings**.
This is a portfolio review, not a claim that the app is production-ready.

## Review findings

### Fix before publishing or sharing the project

1. **A clean setup is not reproducible from the README as written.** The
   `Reproduce` section calls `step1b_probe.py` and `step2b_columns.py`, but neither
   file is present in the project directory. Also, `pyproject.toml` omits direct
   dependencies needed by the documented app and pipeline, including Streamlit
   and the PDF-processing packages. `requirements.txt` includes some of these,
   but its contents do not match the comment that says it is aligned with
   `pyproject.toml`. A fresh `uv sync` therefore cannot be relied on to produce
   the environment described in the README.
   **Suggested fix:** choose one dependency manifest as canonical; include all
   runtime and pipeline dependencies there, then update the README to use only
   preprocessing scripts that exist (or restore the missing scripts).

2. **Protect the API key and clean generated files before publishing.** A `.env`
   file is present in the project directory and there is no `.gitignore` there.
   The workspace is not a Git repository, so this review cannot determine
   whether the file has ever been committed. Do not publish its contents. Add
   `.env`, virtual environments, local caches, model indexes, and generated
   artifacts to `.gitignore`; provide a `.env.example` containing variable names
   only. If a real key was ever committed or shared, revoke and replace it.

### Reliability and evaluation limitations

3. **The app can give a confidently wrong financial answer.** The project’s own
   grading records 13 correct, 1 partial, 2 wrong, and 1 abstained answer across
   17 held-out questions. Documented failure modes include confusing headline
   metrics with statement metrics (for example PAT/revenue), attaching a
   comparative-year figure to the wrong year (`q37`), and misses on some
   named-basis totals. These are consequential for financial Q&A, even though
   the small evaluation set makes the rates imprecise.
   **Suggested fix:** distinguish headline and audited-statement measures in
   both retrieval metadata and answer instructions; require explicit year,
   basis, unit, and measure checks before presenting a figure; abstain when
   those fields cannot be matched. Add targeted regression cases for every
   known failure.

4. **The final answer-quality test is not fully independent.** The README states
   that page completion was designed after inspecting test results, and the
   project notes say it was adopted after it raised answer-text-in-context from
   23 to 28. The pre-registered retrieval comparison remains useful, but the
   final answer-quality results include a component selected after test
   inspection. The test set is also small (17 questions), graded by one person,
   and the development answers used multiple Gemini models.
   **Suggested fix:** describe the 17-question result as preliminary, not a
   general performance estimate. Freeze the complete pipeline before creating
   a new test set; have a second reviewer grade a sample and report agreement.

5. **Document extraction and basis tagging need focused validation.** Table
   content is represented as line-preserving text, with statements split across
   chunks. Standalone/consolidated statement ranges are inferred from report
   pages and narrative pages use keyword tagging. The project records six
   doubled-letter headings and a potentially non-comparable FY24 standalone
   profit across two reports. These are known data-quality risks, not just
   cosmetic cleanup.
   **Suggested fix:** add page-level checks for statement boundaries, units,
   year-column headings, and restatements; retain source-page evidence for each
   tagged chunk; add regression tests using the problematic pages.

### Presentation and maintenance

6. **The README screenshot link is broken.** It points to `docs_app.png` beside
   the README, while the image is located under `src/`. Move/copy the image to
   the documented location or correct the relative link.

7. **The README contains stale setup/evaluation text.** It still says
   `TODO: add the freeze date` even though `eval/FREEZE.md` records
   `2026-10-21 17:00`. Its reproduction steps refer to missing preprocessing
   scripts (finding 1). Update these before using the README as the project
   landing page.

8. **The workspace contains development leftovers.** It includes a
   `step2_chunk.py.bak`, several diagnostic scripts, a local virtual
   environment, cached report text, a Chroma database, and LLM response cache.
   Some are useful for reproducibility, but the public project should clearly
   separate source, evaluation assets, and machine-specific/generated data.
   Check the cache contents and size before deciding what belongs in a public
   repository.

## Interview preparation

Use the answers as truthful starting points, not scripts to memorize. Be ready
to show the relevant code, explain what was measured, and distinguish measured
results from proposed improvements.

### Project walkthrough and design

**1. Give me the 60–90 second overview of this project.**

**Sample answer:** “I built a retrieval-augmented question-answering app over
three Aditya Birla Capital annual reports, about 1,650 PDF pages. I extract and
clean page text, preserve table rows as text, split pages into chunks, attach
fiscal-year, page, basis, and content-type metadata, then create local
sentence-transformer embeddings in Chroma. At query time I combine vector
retrieval with a BM25-style lexical ranker using reciprocal-rank fusion, apply
year and accounting-basis filters, and send the selected excerpts to Gemini.
The Streamlit UI shows page citations and the retrieved passages. I also built a
36-question evidence-checked retrieval set and manually graded generated
answers. The main lesson was that retrieval metrics alone do not guarantee
correct financial answers: year columns, basis, and the definition of a metric
matter just as much.”

**2. Why did you choose RAG instead of fine-tuning a language model?**

**Sample answer:** “The information is in a bounded collection of changing
documents, and users need traceable page evidence. RAG lets me update the
corpus and inspect the retrieved source without training a model on the reports.
Fine-tuning could help with response style or domain vocabulary, but it would
not reliably encode exact, changing statement values or provide citations by
itself.”

**3. Walk through what happens to a question.**

**Sample answer:** “The app optionally condenses a follow-up into a standalone
question. The retriever detects explicit fiscal years and accounting basis,
searches matching metadata buckets with vector and lexical rankings, fuses the
rankings, and may add a previous page for continuation tables. The generator
completes chunks from the best retrieved pages, labels each excerpt with a
number and source metadata, asks Gemini to answer only from those excerpts, and
parses cited excerpt numbers. The UI displays the answer, citations, and
retrieved text.”

**4. Why use both vector and lexical search?**

**Sample answer:** “Vector search helps with paraphrases, but exact company
names, line-item labels, and uncommon terms can be weak matches. Lexical search
helps with exact terms and word pairs. I combine the two rankings with
reciprocal-rank fusion rather than adding raw scores, because vector distances
and lexical scores are on different scales. In this evaluation, hybrid search
improved bge-small hit@5 from 0.44 to 0.72 overall, though this is a small,
hand-authored question set.”

**5. What exactly is your lexical ranker? Is it standard BM25?**

**Sample answer:** “It is BM25-style rather than a library implementation. I
tokenize each chunk, compute term frequency and document frequency per
fiscal-year/basis bucket, apply a BM25-like score with length normalization,
and add a configurable bonus for matching adjacent query-word pairs. I retain
only the strongest chunk per page for the lexical ranking, then fuse it with
the vector ranking using RRF. I would be precise about calling it
BM25-style—not claim it is a canonical BM25 implementation.”

**6. How did you choose chunk sizes?**

**Sample answer:** “Narrative text uses 800-character chunks with 120
characters of overlap. Table pages use smaller approximately 500-character
bodies and repeat the first six header lines so units and column dates travel
with the rows. This preserves financial table context better than treating
every page identically. The trade-off is that tables can still span multiple
chunks, which motivated previous-page expansion and page completion. A next
iteration would compare table-aware row/group chunking against this baseline.”

**7. How do you prevent standalone and consolidated figures from being mixed?**

**Sample answer:** “The chunks have a basis metadata field. The statements are
tagged using report-specific page boundaries, and narrative pages use
keyword-based tags. The query can also explicitly request a basis, and the
answer prompt says not to combine them. However, my evaluation exposed
failures for some named-basis totals, so the metadata and prompt are not
sufficient guarantees. I would improve page-level tagging tests and require
the answer to state the basis and cite evidence that contains the matching
statement heading.”

### Evaluation and failure analysis

**8. What metrics did you use, and why?**

**Sample answer:** “For retrieval I report hit@5, hit@10, mean reciprocal rank,
and context recall. Hit@k checks whether a gold page appears near the top; MRR
rewards ranking it earlier; context recall checks whether at least one gold
page for each required fiscal year appears anywhere in the retrieved context.
For answer quality I manually graded correct, partial, wrong, and abstained.
I also checked whether citations referred to excerpts actually supplied to the
model. That last check verifies citation membership, not whether the cited
passage semantically supports the claim.”

**9. What were your headline results?**

**Sample answer:** “On 36 questions, bge-small hybrid retrieval had 0.72 hit@5
and 0.73 context recall; the held-out retrieval context recall was 0.82 on
batch one. bge-base did not meet the pre-set rule for replacing bge-small:
held-out batch-one context recall was equal, while indexing took about 64
minutes versus 32 minutes for small on my CPU. On 17 held-out generated
answers, 13 were correct, one partial, two wrong, and one abstained. I treat
those answer figures as preliminary because the sample is small and page
completion was selected after inspecting test evidence.”

**10. Why did you select bge-small rather than bge-base?**

**Sample answer:** “The rule I wrote down was to ship bge-base only if it led on
held-out context recall by at least two questions. They tied on the 11-question
first test batch at 0.82, while small took about half as long to index. That
made bge-small the more practical choice for this project. I would not
generalize that result beyond this corpus and question set.”

**11. What is the difference between retrieval failure and generation failure?**

**Sample answer:** “A retrieval failure means the needed evidence did not make
it into the context. A generation failure means the evidence was available but
the model selected, interpreted, or reported it incorrectly. In my diagnostics,
the right page was retrieved for 27 of 36 questions, but the exact answer text
was initially in context for only 23 because a table can be split across
chunks. Completing chunks from the best pages raised that to 28. This is why I
track evidence-in-context separately from page hit rate and answer grade.”

**12. Tell me about a failure and what you learned from it.**

**Sample answer:** “One failure was a multi-year consolidated PAT question.
The system returned the statement’s ‘Profit for the Year’ rather than the
headline PAT definition expected by the question, and it also assigned a
comparative figure to the wrong fiscal year. The issue was not solved by
retrieval alone: the reports contain multiple valid-looking measures and
comparative columns. I would model the measure definition and period explicitly,
retrieve the column headings with each value, and add regression tests for
headline versus audited-statement values.”

**13. What does a valid citation mean in your implementation?**

**Sample answer:** “The generator parses excerpt numbers from the answer and
checks whether those numbers were included in the prompt context. The UI maps
them back to fiscal year, basis, and PDF page. This prevents citations to
nonexistent excerpt IDs, but it does not prove entailment. A model could cite a
real excerpt that does not support its sentence. Semantic support needs a
separate evaluation, potentially with expert review or a carefully validated
claim-evidence checker.”

**14. How did you avoid test leakage?**

**Sample answer:** “I froze the retriever constants and chunk file before
writing the held-out questions, and the freeze fingerprints are recorded. I
need to qualify that: page completion was added after inspecting test
diagnostics, so the final end-to-end answer-quality result is not a fully
untouched test. I would keep the original frozen retrieval comparison as
reported, then freeze the complete pipeline and evaluate it on a newly authored
test set.”

**15. How would you improve the quality of the evaluation?**

**Sample answer:** “I would expand and stratify the question set by table,
narrative, basis, comparison, and ambiguity; write a new held-out set only
after the full pipeline is frozen; and have at least two reviewers grade
answers against page evidence. I would report agreement, confidence intervals,
and separate retrieval, evidence-in-context, citation-support, and answer
correctness metrics. I would also include adversarial cases such as restated
comparatives and ambiguous financial measures.”

### ML, AI engineering, and production questions

**16. How would you choose between a larger embedding model and a reranker?**

**Sample answer:** “I would first identify whether misses come from candidate
recall or ordering. If the right passage is absent from the candidate set, I
would work on query expansion, chunking, or embeddings. If it is present but
ranked too low, a cross-encoder reranker over a small candidate set may help.
I would compare both against the same frozen benchmark and include added
latency, memory, and cost. The current results suggest the lexical hybrid
provides more benefit than simply moving from small to base for this task.”

**17. How would you test query rewriting?**

**Sample answer:** “I would compare rewriting on and off over the same frozen
questions, track both the rewritten query and final retrieval, and report
results by question type. I would test that rewriting never changes the
requested fiscal year or basis, and measure added latency, API failures, and
cost. It is implemented in the project but not evaluated, so I would not claim
it improves accuracy yet.”

**18. How would you reduce hallucinations for financial questions?**

**Sample answer:** “I would make the answer schema explicit: metric definition,
fiscal period, accounting basis, value, unit, and supporting excerpt IDs. I
would validate that the context contains matching headings and years, require
abstention for missing or conflicting evidence, and test number and column
selection separately. Citation formatting alone is not enough; every answer
needs evidence support checks and human-reviewed test cases.”

**19. What would you monitor after deployment?**

**Sample answer:** “I would monitor latency and failures by stage, retrieval
coverage, empty or low-confidence contexts, citation validity and support,
abstention rate, and user corrections. I would sample answers for human
review, watch for corpus/version drift, and rerun a regression suite after
changing parsers, chunks, embeddings, prompts, or LLM versions. For financial
data, I would also audit year, basis, unit, and metric-definition errors as
separate categories.”

**20. What are the privacy implications of your design?**

**Sample answer:** “PDF extraction, embeddings, search, and the vector database
are local in this design. Prompts and retrieved excerpts sent for answering or
rewriting go to Gemini, so the system is not fully local. For a company
deployment I would confirm data-handling requirements, minimize sent context,
avoid logging sensitive prompts, use approved model endpoints, and make the
external call explicit to users.”

**21. How would you scale this beyond three reports?**

**Sample answer:** “I would build a versioned ingestion pipeline with document
and page IDs, extraction-quality checks, idempotent indexing, and metadata
schemas for entity, period, basis, and document type. I would batch embedding
jobs, partition or filter the vector index, and evaluate retrieval on a
representative benchmark before promoting an index. I would also define
retention and source-document access rules. I would not assume that simply
increasing top-k is a safe scaling strategy because it can add noise and
increase context cost.”

**22. What would you do if the answer is wrong but the right page was retrieved?**

**Sample answer:** “I would inspect whether the exact evidence text and its
column headings were in the model context. If not, the problem is chunking or
context construction. If they were, I would inspect ambiguity in the question,
the answer prompt, and model behavior, then add a targeted regression case.
For a high-stakes figure I would prefer a deterministic extraction or
calculation path after evidence identification rather than relying on free-form
generation.”

### Additional questions to practice

- What is the difference between precision, recall, hit rate, and MRR?
- Why can a high retrieval score coexist with poor answer quality?
- When would you use MMR, and what diversity problem would it address?
- How would you select top-k and a context budget systematically?
- How would you identify and handle duplicate or conflicting evidence?
- What is data leakage in model evaluation, and how is it different from
  ordinary overfitting?
- How would you compare two answer models while controlling for prompt,
  decoding, and question difficulty?
- When would you use OCR, and how would you detect extraction failures?
- How would you design an experiment to test whether a parser change helps?
- How would you handle a report that restates a prior year’s comparative
  financial values?
- How would you secure and rotate an API key in development and deployment?
- What should be cached, and how would you avoid stale or cross-model cache
  results?
- How would you make a multi-step RAG pipeline observable and debuggable?
- When is a SQL or deterministic calculation workflow better than an LLM?
- Describe a time an initial result changed your implementation or your
  interpretation of the problem.

## Suggested order of remediation

1. Add `.gitignore` and verify no secret or machine-specific files are exposed.
2. Make the dependency manifest and clean-install instructions agree.
3. Fix the README image path and freeze-date placeholder.
4. Add regression tests for known basis, year-column, headline/statement, and
   extraction failures.
5. Freeze a complete pipeline and evaluate it on a larger, independently
   authored and preferably double-graded test set.

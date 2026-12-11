# Decisions — Legal RAG v2

Each decision: what we chose, why, what we rejected, and the evidence.
Newest decisions at the bottom.

---

## Problems found in the source PDFs (summary)

| Problem | What it looks like | Cause | Fix | Decision |
|---|---|---|---|---|
| Missing spaces | `apoliceofficer` | Letters squeezed on justified Gazette lines | pdfplumber `x_tolerance=1` | D11 |
| False "glued" alarm | `the……day……`, `_____` | Metric counted dots and underscores | Count only runs of letters | D16 |
| Side titles mixed into law | `…human life or the Act` / `endangering` | Title column read together with the law column | Crop by x-position (Gazette Acts only) | D17, D19 |
| Act citations in margin | `37 of 1967.` | Margin note printed on the same line | Match `N of YYYY`; keep as metadata | D17 |
| Different print layout | DPDP text outside 110–480 | DPDP is single-column India Code, not Gazette | No crop for DPDP | D19 |
| Full-width tables | BNSS offences table | Schedule spans the whole page | Table route, not the crop | D19 |
| Blank forms | `To……(name)` | BNSS Second Schedule templates | Skip in v2 | D13 |
| Signature stamp | Scrambled letters, BNS p.102 | Overlapping signature text | Drop by position (to confirm) | D18 |
| Page header | `Sec. 1] THE GAZETTE…` | Printed at the top of every page | Cut the top band (to measure) | — |

---

## D1: uv with a lockfile for dependencies
- **Chose:** uv; `pyproject.toml` + `uv.lock`; run everything via `uv run`.
- **Why:** identical library versions on laptop, CI and Docker.
- **Rejected:** pip + requirements.txt (v1), which didn't lock sub-dependencies.

## D2: Code quality tools on every change
- **Chose:** pytest (logic), ruff (style/bugs), mypy (types); src/ layout.
- **Why:** catch mistakes before they reach data or users.
- **Rule:** run `ruff check`, `mypy src` and `pytest` before every commit.

## D3: Pydantic models at data boundaries
- **Chose:** every structured record (e.g. `PageScan`) is a Pydantic model with rules.
- **Why:** bad data fails loudly where it's created.
- **Evidence:** caught a misspelled field (`long_token_ration`) and `page_num=0` during development.

## D4: Write the code myself in VS Code with Copilot inline suggestions
- **Chose:** inline completions only, one function at a time.
- **Rejected:** agent / multi-file generation modes.
- **Why:** every line must be explainable in an interview.
- **Evidence:** tests caught two plausible-but-wrong suggestions (counting "section N" references as section starts; generic marker patterns that didn't match the Acts).

## D5: Ingestion pipeline in 10 steps
Scan → batch → triage → parse → clean → stitch → heading tree → chunk by type → enrich/dedupe/label → embed/store/check.
- **Why:** the source PDFs are dirty; each step has one job and one check.

## D6: Measure every page before parsing (scan report)
- **Chose:** a per-page scan with deterministic signals (`long_token_ratio`, `garbled_count`, `section_starts`, markers, role).
- **Why:** route pages by measured problems, not guesses.
- **Rejected:** parse everything blindly (v1), whose problems only surfaced as bad answers.

## D7: Never let an LLM edit the law text
- **Chose:** deterministic fixes based on the PDF's own character positions; an LLM only as a last resort for flagged pages.
- **Why:** legal text must stay word for word; an LLM can reword it or invent numbers.

## D8: pdfplumber for scanning
- **Why:** gives every character with its position, plus lines and boxes, in one library.
- **Rejected for now:** PyMuPDF (faster, but speed doesn't matter at 423 pages).

## D9: Text signals kept separate from PDF code
- **Chose:** `text_signals.py` (text only) and `scan.py` (PDF reading).
- **Why:** text functions are unit-tested with typed strings; no PDF needed.

## D10: Page roles from an ordered state machine
- **Chose:** each page reports markers; roles are assigned by walking pages in order.
- **Why:** a page can't know its role alone.
- **Evidence:** DPDP page 4 is table of contents but contains "THE SCHEDULE." A per-page rule would mislabel it; the state machine labels it `toc` (covered by an integration test).

  | Act | Glued pages at 3 | Glued pages at 1 |
  |---|---|---|
  | BNS | 102 / 102 | 0 |
  | BSA | 47 / 47 | 0 |
  | BNSS | 0 / 249 | 0 |
  | DPDP | 0 / 25 | 0 |

## D12: No OCR / expensive parser needed for these Acts (so far)
- **Evidence:** `garbled_count` = 0 on all 423 pages.
- **Evidence:** every page has a text layer: minimum characters per page are
  BNS 1452, BNSS 1014, BSA 1427, DPDP 100 (the cover page).
- **Conclusion:** all 423 pages go through the cheap parser; no OCR route needed.

## D13: Skip BNSS Second Schedule (Forms) in v2
- **What:** BNSS pages 190–249 (60 pages, ~a quarter of BNSS) are blank form templates, not provisions.
- **Why:** they would pollute retrieval with "To......(name)" text; v1 indexed them.
- **Revisit when:** usage data shows users asking about forms. Adding them later is a new route + chunk type, not a rebuild (ingestion is re-runnable).

## D14: Source PDFs are not stored in git
- **Chose:** `data/raw/` in `.gitignore`; later moves to cloud storage (S3).
- **Consequence:** integration tests that need PDFs are skipped when the files are absent.

## D15: Logging instead of print
- **Why:** log lines carry time and level, and can be sent to files or monitoring later.

---
## D16: "Glued word" = more than 25 letters in a row
- **Chose:** `long_token_ratio` counts words containing a run of 26+ letters.
- **Why:** the first version counted any long token, so BNSS form blanks
  ("the.......day") and underscore rule lines showed up as 60 false "glued" pages.
- **Evidence:** after the fix, 0 glued pages across all 423 pages at x_tolerance=1.
- **Lesson:** check what a metric is actually counting before trusting its number.

## D17: Gazette pages are read as three columns, not one
- **Layout (BNS, measured):** law text in x ≈ 110–480 on every page; side titles
  in the outer margin (left on even pages, right on odd); Act citations
  ("37 of 1967.") in a margin.
- **Rule:** margin text matching `<number> of <year>` = citation (kept as
  cross-reference metadata); other margin text = section title.
- **Evidence:** even pages of BNS: 14 right-margin lines, all citations;
  only exception = the signature stamp on page 102.
- **Rejected:** reading straight across the page (v1), which wove titles into the law.

## D18: Drop the digital-signature stamp
- **Found:** BNS page 102 carries scrambled, overlapping signature text.
- **Note:** not detectable by `garbled_count` (real letters) or by rotation
  (`rotated_chars` = 0 on every page; tested). Next candidate: position
  (bottom band of the last page).
  Candidate signal: count rotated (non-upright) characters per page.

## D19: Layout routes are decided per Act and per page role
- **BNS / BNSS / BSA body pages:** three-column crop (law band x ≈ 110–480).
- **DPDP body pages:** single column (India Code print), no crop. Its text
  runs outside 110–480 on both sides.
- **Schedule pages (all Acts):** full-width tables, so table handler, not the crop.
- **Evidence:** margin-word counts by Act × role × even/odd page
  (`scripts/margin_report.py`). BNSS odd-page left-margin words turned out
  to be the page header ("Sec. 1]" + rule line, top ≈ 46–50) plus 19 Act citations.

  ## D20: Remove the page header using each page's own rule line
- **Chose:** drop everything at or above the page's rule line (`_____` under the header).
- **Rejected:** one fixed y-cut. Measured header ends differ by Act
  (rule line lowest at BNS 68.0, BSA 68.0, BNSS 49.6), so a cut set from BNSS
  (y ≈ 56) would leave the BNS/BSA header in place.
- **Evidence:** on every body page of BNS, BNSS and BSA, all law text starts
  below the rule line (gap 14–18 points).
- **Exceptions:** page 1 has a masthead instead (cut at "…published for general
  information:—" and save the metadata); BNS page 102 has no rule line, so review.

  ## D21: One Act = one batch, processed sequentially
- **Why:** a full scan of all 423 pages takes ~20 s, so parallelism adds
  complexity for no real gain. Per-Act batches mean one failing Act can be
  re-run alone without touching the others.
- **Revisit when:** the corpus grows (e.g. judgments), and run time matters.

## D22: Schedules are routed by an explicit table, found by their heading
- **Found:** BNSS "THE FIRST SCHEDULE" starts p.158 (offences table, 32 pages);
  "THE SECOND SCHEDULE" starts p.190 (forms, 60 pages); BSA "THE SCHEDULE"
  starts p.46 (Section 63 certificate, a form); DPDP "THE SCHEDULE" p.24 (penalties).
- **Routing table:**

  | Act | Schedule | Route |
  |---|---|---|
  | BNSS | FIRST | TABLE |
  | BNSS | SECOND | SKIP (forms) |
  | BSA | THE | SKIP (form, consistent with D13) |
  | DPDP | THE | TABLE |


  ## D23: Pydantic models reject unknown fields
- **Chose:** `model_config = ConfigDict(extra="forbid")` on every model.
- **Why:** Pydantic's default silently drops unknown fields. A typo
  (`chedule_heading`) discarded every page's schedule heading with no error;
  only the BNSS integration test caught it.
- **Lesson:** unit tests prove each function; integration tests prove
  the connections between them.


## D24: Triage rules (first match wins)
1. No text or any garbled characters → EXPENSIVE
2. Front/back matter → SKIP · Table of contents → REFERENCE
3. Schedule pages → routing table (D22); unknown schedule → REVIEW
4. Gazette Acts: page 1 → FIRST_PAGE; no rule line → REVIEW; else GAZETTE_BODY
5. DPDP body → SINGLE_COLUMN
6. Anything else → REVIEW (nothing is dropped silently)
- **Result (all 423 pages, matched the prediction exactly):** 355 to parse,
  65 skipped, 2 reference, 1 review (BNS p.102), 0 OCR.

- **Why a table:** readable, reviewable, and a new Act is one more row.
- **Why headings, not page numbers:** headings survive a new edition with
  different page numbers.


  ## D25: Elements use Pydantic, not TypedDict
- **Chose:** `Element` is a Pydantic model (`extra="forbid"`, field rules).
- **Considered:** `TypedDict`, which is lighter (a plain dict), but only checked by
  mypy before running, with no checks while the code runs and no value rules.
- **Why Pydantic:** elements carry raw PDF text and are written to disk
  (a boundary); a typo must fail on the spot (lesson from `chedule_heading`, D23);
  consistent with `PageScan`.
- **When TypedDict would win:** many tiny internal records in a hot loop that
  never leave the code.

  ## D26: Keep x_tolerance=1; 0.5 rejected
- **Tested:** x_tolerance=0.5 on all 423 pages, counting words not in the
  system word list (scripts/compare_tolerance.py).
- **Result:** 0.5 fixes some two-word glues (e.g. "paidto" → "paid to" on BNS p.41)
  but splits spaced capital headings in every Act ("regi stered", "parliam ent",
  "infor mation", "origi nally"); net unknown-word count is worse for BNS, BSA, DPDP.
- **Known limitation:** rare two-word glues remain at x_tolerance=1
  (e.g. "paidto", "issaid", "finewhich").
- **Measurement caveat:** the word list lacks British spellings and inflections
  ("offence", "rupees"), so counts are noisy. Good enough to see splits, not to
  count glues precisely.
- **Later options:** retrieval tolerates rare glues (embeddings + keyword search);
  a targeted repair that splits an unknown token only when both halves are
  known words, evaluated before use.


## D30 — Tables: cut columns by x, start rows at the section number

**Problem:** pdfplumber's `find_tables()` finds nothing. The BNSS First Schedule (pp. 158–189) and the DPDP Schedule (p. 21) have no vertical lines, only horizontal rules.

**Decision:** Treat them as whitespace tables.
- Data band: between the heading box and the bottom rule.
- Columns: fixed x cut points per table (BNSS 6 columns, DPDP 3).
- A new row starts when the first column holds a number (e.g. `57`, `58 (a)`, `1.`); lines with an empty first column join the current row.
- A row at the top of a page with no number is marked a continuation; the stitch step joins it to the previous page.
- Page 158 explanatory notes are kept as normal text (they define "cognizable").

**Checked:** No chapter rows inside the table — "Chapter" appears only inside cell text (pp. 173, 179).

**Rejected:** `find_tables()` (needs a grid); OCR or a vision model (slow, costly, and unnecessary when the text and positions are exact).

## D31 — Table columns: measure edges per page, plus a number rule

**Problem:** Column starts shift a few points between pages (Cognizable 285 on p159, 292 on p189) and even between rows on one page (Defamation rows on p188). Fixed edges put words in the wrong column, e.g. the "2" of "imprisonment for 2 years" landed in Cognizable.

**Decision:**
1. Edges are measured per page: the most common word x near each column's usual start, minus 2.
2. In BNSS columns 4–6 (Cognizable, Bailable, Court) a cell line never starts with a number, because those columns only hold fixed phrases. A leading number moves to the column on its left.

**Rejected:** one fixed set of edges (fails across pages); splitting by horizontal gaps (gaps between columns are as small as 2–4 pt, same as between words).


## D32 — Tables: row gaps, asymmetric column search, several tables per page

**Measured on all 32 BNSS pages:** wrapped lines are 9–10 pt apart; a new version of a section with no number ("If not committed.") is 13–18 pt (21 cases). Nothing falls between 10 and 13.

**Decisions:**
1. A gap > 11.5 pt starts a new row; it inherits the section number above.
2. Column search window is 4 pt left / 20 pt right of the usual start (columns shift right up to 18 pt, left at most 3). The old ±12 window put 19 words in the wrong column; the new one puts 0.
3. A page can hold several tables, one per column-number row, each with its own `TableSpec`. BNSS page 189 has Part II (offences against other laws, 4 columns, 3 rows).
4. Part II uses fixed edges: with 3 rows, measuring by "most common x" picked the wrong spot.
5. A row with no number at the top of a page is a new version whose section number is on the previous page (checked: all 4 cases). The stitch step copies the number; it does not merge text.

**Result:** BNSS 469 rows (466 main + 3 Part II), DPDP 7.


## D33 — Clean: only two rules, both measured

**Measured on all four Acts (parsed pages only):**
- Small-caps splits: 0 (only in the old India Code copy; gone with D29).
- Glued words: 1 in the whole corpus ("diseasedangerous", BNS p74) — known limitation, no rule.
- Curly quotes: 566 → straightened, so searches match what users type.
- Section spacing "58 (a)" vs "58(b)": 1 of 466 rows → written one way.
- Line-end hyphens: 21 → handled in Step 6 (stitch), where lines are joined.

**Decision:** clean returns new copies (models are frozen), so raw text stays available for comparison. Dashes are kept: "—" is part of legal style.

**Rejected:** a general spell-fixer (one glued word doesn't justify the risk of "fixing" legal terms like "undertrial" or "awardable").


## D34 — Stitch: one pass for law lines, one pass for the margin

**Measured on all four Acts:** 76/102 BNS pages (and every BNSS page) start mid-section; side titles sit up to 5 pt off their section's first line; BNSS prints the page number inside the law band on 154 pages; BNS §192 is printed "192.Whoever" (no space).

**Decisions:**
1. Law lines in reading order: a numbered line opens a SECTION; CHAPTER/PART opens a heading; a capital-letter line right after it is the chapter title; a centred line just before a section is a SUBHEADING; everything else joins the open block — so sections continue across pages.
2. Margin pass: a side title or citation belongs to the section starting on or up to 6 pt below its line; above a page's first section, to the section running on.
3. Running page numbers (a line equal to its page number) are dropped.
4. Broken words are repaired by asking the Act itself: "imprison-"+"ment" → "imprisonment" (used 1,331 times), "property-"+"mark" keeps its hyphen ("propertymark" never appears).
5. Page-start table rows take the section number of the row before them.
6. `pipeline.load_act` is the one place that routes pages; stitch and tests use it.

**Result:** BNS 358, BNSS 531, BSA 170, DPDP 44 sections — all numbers present once, all titled.

**Known issue:** BNSS §359 has a 3-column compounding table inside the section (pp. 108–111); it is parsed as body text, so its rows read mixed line by line. To be fixed separately (D35).

**Rejected:** a fixed list of word joins (misses new cases); an English dictionary for hyphens (doesn't know legal compounds like "house-trespass").


## D35 — Tables inside a section (BNSS §359)

**Problem:** §359 prints two compounding tables (offence | section | who may compound) inside normal body pages 108–111, so the body parser mixed the columns into the section text.

**Measured:** only these 4 pages, in all four Acts, have a column-number row on a body page. Row gaps are 12.7 pt inside a row vs 13 pt between rows — too close to split on.

**Decision:** cut the table area out (from its heading box to the next drawn line, or the page end on p108); read it with fixed column edges (offence < 250 < section < 330 < person); a new row starts on every line with a section number. The body parser skips that area. Rows are labelled "359(1)" (without the Court's permission) and "359(2)" (with permission).

**Result:** 37 + 13 = 50 rows, each checked by eye; §359 text drops from 8,075 jumbled characters to 2,258 clean ones.

**Rejected:** gap-based rows (12.7 vs 13 pt); routing the whole pages to TABLE (the pages also hold the section's own text).
## Not yet decided (discussed only)

## D36 — Heading tree, and long sub-headings

**Decision:** build_tree walks the Blocks in order, remembering the current part, chapter and sub-heading, and writes them onto each Section. A new chapter clears the sub-heading; a new part clears both. `Section.path` is computed, not stored (e.g. "BNS > Chapter XIX > Of defamation > Section 356").

**Found while measuring:** 5 long sub-headings start left of x=190 (151–189) and were missed in Step 6. Lowering the limit alone would also catch ordinary last lines of sections at x=166 ("to be triable."). Rule: left of 190, a heading must start with a capital letter. Checked on every line before a section in all four Acts: all real sub-headings found, no false ones.

**Result:** BNS 20 chapters / 27 sub-headings; BNSS 39 / 24; BSA 4 parts / 12 chapters / 10 sub-headings; DPDP 9 chapters. Every section has a chapter.


## D37 — Chunking: structure-aware, recursive, with metadata

**Method:** structure-aware recursive chunking + contextual header + section as parent.
A section that fits 250 words is one chunk (898 of 1,103). A longer one is cut at its own structure, strongest first: sub-sections → Explanation/Illustration/Exception/proviso → clauses → sentences → semicolons/commas; small pieces are packed back up to the limit. Cuts before "(1)"/"(a)" only after . : ; — so "sub-section (1)" in a sentence is never a cut point. A short lead-in ("Whoever—") is repeated on every piece cut from it. Each table row is one chunk ("column: value"); 21 condition-only rows carry their section's offence.

**Limit:** 250 words (~350 tokens) so header + chunk + question fit a 512-token reranker; re-check with the real tokenizer when the model is chosen.

**Metadata on every chunk:** act, part, chapter number/title, sub-heading, section id/number/title, sub-sections covered, schedule, refers_to, pages. Sub-sections only for sections starting "N. (1)" (440); checked: every piece gets them and together they cover the section exactly. Table rows link to the sections they describe (522 of 526; the 4 others correctly have none).

**Result:** 1,453 section chunks + 526 table-row chunks = 1,979; no word lost or added.

**Rejected:** fixed windows / overlap (cut sections; D2); semantic chunking (the law marks its own boundaries); LLM/proposition chunking and PageIndex (paid, not repeatable, rewrites or drops the law); late chunking (little gain with headers).

- **Chunking:** contextual chunks for search + full section sent to the LLM, vs contextual chunks only.


D38 — Cross-references are read with rules, stored as section ids
Each section gets cross_refs (["BNS-122", ...]), found by regex over its text.
The Act is decided by what the text says: no law named → this Act; "that/the
said Sanhita", "thereof" → the last law named before it; "following sections of
X, namely" → X for the whole list. Links to other laws, to missing sections,
to itself, and inside amending sections are dropped, not guessed.
Rejected: LLM extraction (slow, can invent links, not repeatable);
"no law named = this Act" alone (sent 240+ BNS links to BNSS).
Known miss: 1 link in BNSS 283.
- **Tables (BNSS First Schedule):** one chunk per row + stored as structured rows.
- **Side titles in Gazette pages:** detect the side column by character x-positions and crop it.


D39 — Embedding model: snowflake-arctic-embed-l-v2.0; reranker: bge-reranker-v2-m3
Tested on 48 formal goldens (v1, 3 labels fixed) and 24 plain-language goldens
(16 English, 8 Hinglish), all 1,979 chunks. scripts/eval_embeddings.py,
reports/embedding_eval*.json.
Formal: bge-m3, Arctic, EmbeddingGemma tie (R@10 0.979; reranked R@1 0.833).
Plain, no rewrite: Arctic R@10 0.875 vs bge-m3 0.708, BM25 0.458; Hinglish
0.75 vs 0.50. With the rewriter (D40) Arctic and bge-m3 tie exactly, so Arctic
is chosen for the fallback path (LLM unavailable). Apache 2.0, multilingual.
Rejected: Gemma (gated licence, missed BNSS_005 after rerank); Qwen3-0.6B (out
of memory on M1 8 GB, not measured). Longest chunk 422 tokens: none over 512.

D40 — Query rewriting with Claude Haiku (SearchPlan), original kept, no hard Act filter
Claude returns {acts, legal_query, sub_queries} in the law's own words; any
section number the user did not write is removed in code. Search runs with
the user's words AND the rewrite (best score per chunk); the reranker reads
both. The Acts are a hint only, not a filter.
Measured (Arctic, reranked):  formal R@1 0.833 -> 0.854, R@10 1.0 -> 1.0
                              plain  R@1 0.50  -> 0.875, R@10 0.833 -> 1.0
Rejected: rewrite alone (formal R@1 fell to 0.81: paraphrase drops exact
terms); hard Act filter (DPDP_009 excluded: question named "this Act", not
DPDP); HyDE (invents legal text); multi-query x5 (cost, no need at 100%).
Caveat: plain questions and rewrites both come from Claude models; re-test
on questions from real users.
D41 — Storage: Postgres 17 + pgvector, 3 tables (db/schema.sql)
Local: pgvector/pgvector:pg17 in Docker via Colima (docker-compose.yml);
cloud: Supabase (Mumbai, RLS on), same schema; only DATABASE_URL differs (.env).
Tables: ingest_runs (model per load, so vectors never mix), sections (full
text + cross_refs text[] for one-hop links), chunks (vector(1024) + generated
tsvector for keyword search, run_id ON DELETE CASCADE).
No vector index: 1,979 rows, exact cosine scan takes ms; HNSW past ~50k rows.
Rejected: FAISS (no metadata, filters or keyword search); separate vector or
graph DB (extra service); one big table (section text repeated per chunk);
Docker Desktop (Colima is lighter on an 8 GB Mac).

D42 — Memory: short-term only
messages + conversations tables; last 6 messages verbatim + a Haiku summary
of older turns, used by the rewriter (follow-ups) and the answer step.
No long-term memory in v2 (no accounts; DPDP risk). Later, only user-set
preferences, never case details. Logs: query_logs, 90 days, PII masked.
v3 idea: law-firm agent with MCP tools (search_law, get_case, search_documents),
permission-aware and DPDP-compliant; search_law is built as a clean function now.

D43 — Caching: four layers, exact-match only
Embedding (chunks.content_hash: only new/changed text is re-embedded),
rewrite (first questions, 30 days), Anthropic prompt caching (system prompt),
answer (exact first question + run_id, 7 days; cleared on reload).
Rejected: semantic answer cache (near-identical questions can need opposite
legal answers), Redis (extra service), LangGraph checkpointer (for the v3 agent).


D44 — Search inside Postgres: hybrid with keyword on the rewrite only
pgvector cosine matches the numpy eval exactly (vector R@10 0.979 formal, 0.875 plain).
Keyword: Postgres ts_rank (not ts_rank_cd), any-word query; R@10 0.938 / 0.417.
Chosen: vector lists for own words + rewrite, keyword list for the rewrite only,
fused by RRF (k=60). R@10 formal 0.979, plain 1.0; only BNSS_005 missed (the
reranker recovers it). Fallback without a rewrite: vector only (hybrid on raw
words was worse than vector: plain R@1 0.333 vs 0.542).
Speed: Docker 56 ms; Supabase ~340 ms per query trip (to be cut by sending all
searches in one SQL query).



D45 — HNSW vector index after all (revises D41)
Supabase free tier: exact scan of 1,979 vectors took 712 ms (EXPLAIN ANALYZE);
with HNSW (vector_cosine_ops) 20 ms. Accuracy unchanged on all 72 goldens.
hnsw.ef_search set to 100 per connection: the default 40 would cap results
below our LIMIT 50. Search medians: Docker 9 ms vector / 50 ms hybrid+rewrite;
Supabase 184 / 689 ms (remaining: one network trip + keyword scoring on a small
CPU). Stopped optimizing: answer generation will take seconds.
Lesson: "no index below 50k rows" held on the Mac but not on a small cloud CPU.


D46 — Keep the reranker (bge-reranker-v2-m3, float16), made cheaper
M1 8 GB timing per new question: rewrite ~2 s, embed 0.6 s, SQL 0.1 s, rerank
60 pairs ~10 s (memory-bound). Kept: it lifts R@1 (~0.72 -> ~0.85).
To cut cost: rerank top 20 chunks against the legal query only (20 pairs);
search-result cache for repeated questions. Both to be re-checked on the 72
goldens. Models load in float16 (half the memory).
D47 — Answer step, Schedule rows, guardrails (Steps 12-15)
Answer: Claude Sonnet writes from the given sources only (system prompt, 8 rules);
every citation is checked in code ([BNS-318], [BNS-318(1)], lists, row ids like
[BNSS-FIRST-383]); a made-up citation triggers one rewrite, then a visible note.
Short answers (~150-250 words, cap 1,500 tokens): first run had 12/76 cut off.
Schedule table rows (bailable, cognizable, court, DPDP penalties) are given as
their own sources (up to 3): turning a row into its section lost "Bailable".
Memory: last 6 messages; caches for first questions only; logs with PII masked.
Guardrails: 1 intent (legal/greeting/out_of_scope/attack) from the same rewrite
call, non-legal gets a fixed reply with no search or answer call; 2 prompt rule
against injected instructions; 3 citation retry; 4 best reranker score logged,
"not found" cut-off to be set from eval data; 5 rate limit 20/min per user.
Rejected: keyword blocklists (would block "murder", "rape"); a separate safety
model per question (extra call). First end-to-end run: found 100%, cited 98-100%,
0 made-up citations in 76 answers. Prompt caching is on but inactive (~570-token
prompt is below the ~1,024-token minimum).
D48 — Load-test findings (Locust, M1 8 GB, local Docker DB)
Tool: Locust (tests/load/locustfile.py), random questions from the 72 goldens,
caches emptied first (repeating 3 questions measured only the answer cache:
17 answers, all under 0.2 s). Per-step times read from query_logs.
1 user, models warm: 12.1 s (rewrite 2.7, embed 0.5, search 0.1, rerank 4.2,
answer 4.5). 1 user, first question after ~2 h idle: 40.9 s (embed 11.7,
rerank 19.8): macOS had moved the models out of RAM, so they reloaded from disk.
2 users at once: 30-39 s each (embed 9-12, rerank 5-21): requests queue behind
the single model lock (Locked in models.py), plus memory pressure.
Claude steps stayed steady (rewrite ~2 s, answer 4-7 s) in every run.
Lesson: on this Mac our own models, not Claude, are the bottleneck under load;
the "mostly waiting on the LLM" estimate holds only on a GPU server.
Fixes (planned, not done): warm-up at API start; a model service that
batches embed/rerank requests, or a GPU, instead of one locked copy; more API
copies behind a load balancer; per-user rate limit; release the DB connection
before the Claude call. Re-test after each fix. Reports: reports/load/.
D49 — Deployment plan for the beta (20-50 users); CPU-only PyTorch on Linux
Where: one AWS EC2 machine in Mumbai (ap-south-1), Graviton (ARM, same chip
family as the M1, so images built on the Mac run there), 8 GB RAM, ~30 GB disk,
switched off at night by a schedule. Two containers via docker compose:
the API (main.py + code + the two small models) and Postgres + pgvector
(the same compose service as on the Mac, data on a disk volume).
Claude via Amazon Bedrock (same models, billed to AWS). Login: Cognito,
invite-only. Website: Amplify. HTTPS for the API through CloudFront.
Models: downloaded once on the server and kept on a disk volume (not baked
into the image), so code updates ship a small image.
Rejected for now: RDS (managed Postgres; revisit for production), DynamoDB
(no SQL or vector search), Kubernetes/ECS (not needed for 20-50 users),
connecting GitHub to AWS (the repo is public; the server clones it).
Step 1: on Linux, torch comes from PyTorch's CPU-only index
(pyproject: [tool.uv.sources] + [[tool.uv.index]], explicit). The default
Linux torch pulled NVIDIA CUDA packages (73 nvidia entries in uv.lock),
several GB a GPU-less server never uses. uv sources only apply to direct
dependencies, so torch was added explicitly (`uv add torch`).
Result: nvidia entries 73 -> 0, packages 138 -> 120, Mac unchanged
(torch 2.15.0 on macOS, 2.15.0+cpu on Linux), 111 unit tests pass.
D50 — Hosting moved to Google Cloud; Claude via Anthropic; login via Supabase + Google
Replaces the AWS parts of D49 (EC2, Bedrock, Cognito, Amplify). Kept from D49:
two Docker containers (API + Postgres/pgvector) via docker compose, models
downloaded once onto a disk volume, CPU-only PyTorch, Postgres in Docker.
Why the change: AWS account/project setup kept blocking progress; the Docker
images are cloud-independent, so moving cost nothing.
Claude: called directly with the Anthropic key (no code change; quality results
still valid). Key only in the server's .env; monthly spend limit in the Anthropic
console. Rejected: Bedrock (AWS), Claude on Vertex AI (one Google bill and no key
on the server, but trial credit doesn't cover it and needs a code change; the
production upgrade), Gemini (different model: all evals would need re-running).
Login: Supabase Auth with Google sign-in only. The Google OAuth app stays in
"Testing", so only listed test users can sign in (invite list, up to 100).
The API verifies the Supabase token (ES256, public JWKS, audience
"authenticated", issuer check) in api/auth.py; AUTH_ENABLED off on the Mac.
Rate limit 10 questions/minute per user (per IP when login is off).
Rejected: Cognito (AWS), email magic links/passwords (extra steps for users),
Clerk/Auth.js/Firebase (Supabase already in use, free up to 50k MAU).
Server (Compute Engine, project legal-rag-login, asia-south1 Mumbai):
- t2d-standard-2 (2 vCPU, 8 GB). E2 cheapest but slowest for CPU reranking;
  N2/N4 20-40% dearer; C3/C4 overkill; GPU fastest but several times the cost.
  8 GB from the measured 3.4 GB API + Postgres + OS; 4 GB too small, 16 GB unneeded.
- Spot, on termination Stop: ~US$41 -> ~25/month; rare interruption is fine for
  a beta, data survives. Production: Standard or several instances.
- Ubuntu 26.04 LTS Minimal (Debian equally fine; Container-Optimized OS more
  locked-down but harder to debug while learning).
- 30 GB balanced persistent disk with the default snapshot schedule (10 GB too
  small; HDD slow for model loading; SSD unnecessary). ~US$28/month total.
- Firewall: HTTP (certificate) + HTTPS only; load-balancer health checks off;
  database and port 8000 not exposed. Alternative: Cloudflare Tunnel, no open ports.
- Server login: browser SSH with Google-managed keys (one admin). Production:
  OS Login + 2-step. Service account: default, unused by the app; production:
  a dedicated least-privilege account.
- Billing: paid account, no credits; budget "legal-rag-monthly" with alerts at
  50/90/100%.

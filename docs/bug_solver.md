# Bug solver: Legal RAG v2

Every real bug we hit while building Legal RAG v2: what we saw, why it happened, how we found it, and the fix. Newest areas last. Design decisions live in `decisions/decisions.md`; this file is only about things that broke.

**Pattern used every time:** reproduce it → measure or read the real error (don't guess) → find the cause → smallest fix → re-run to confirm.

---

## A. Models and evaluation

### 1. The embedding eval ran for 9+ hours and crashed
- **Saw:** a model comparison run took over 9 hours; the Mac swapped heavily and Qwen crashed with "out of memory".
- **Cause:** several large models were loaded at the same time on an 8 GB Mac.
- **Fix:** free each model before loading the next, load the reranker last, and run one model per command.
- **Lesson:** on small machines, memory is the limit, not code.

### 2. The Anthropic call failed with `temperature`
- **Saw:** the rewrite call was rejected by the Anthropic SDK.
- **Cause:** the model call didn't accept a `temperature` argument.
- **Fix:** removed `temperature` from the call.

### 3. The rewrite made some results worse
- **Saw:** with the Claude rewrite switched on, some questions lost their right section (e.g. DPDP_009).
- **Cause:** a hard filter on the Act the rewriter guessed, and paraphrasing that dropped the user's own words.
- **Fix:** keep the original question alongside the rewrite, and use no hard Act filter (D40).

### 4. Four answer-key labels were wrong
- **Saw:** the bot "missed" questions whose answers were actually correct (latest: BNSS_005, where the bot cited Section 222 *Prosecution for defamation* but the key said 221).
- **Cause:** mistakes in the v1 golden set.
- **Fix:** check the law text and correct the label; count it as a key error, not a bot error.
- **Lesson:** when the bot "fails", check the answer key too.

### 5. Citations were under-counted (fix C)
- **Saw:** "cited the right section" looked lower than the answers deserved.
- **Cause:** the citation regex missed forms like sub-sections, lists and Schedule row ids.
- **Fix:** a regex and checker that understand `[BNS-318(4)]`, lists and `[BNSS-FIRST-383]`.

### 6. 12 of 76 answers were cut off mid-sentence (fix A)
- **Saw:** answers ended in the middle of a sentence.
- **Cause:** answers were longer than the token limit.
- **Fix:** a "short answer" rule in the system prompt (about 150–250 words) and a 1,500-token cap. Cut-offs went 12 → 0.

### 7. "Is cheating bailable?" got "the sections don't say" (fix B)
- **Saw:** bail and court questions weren't answered even though the law has the answer.
- **Cause:** Schedule table rows were turned into their parent section, which lost the "Bailable / Non-bailable" column.
- **Fix:** send Schedule rows to Claude as their own sources (D47).

---

## B. Database and search

### 8. The `vector` type was not found in a fresh test database
- **Cause:** `register_vector` ran before the pgvector extension existed in that database.
- **Fix:** `CREATE EXTENSION vector` first, then register.

### 9. Supabase returned vectors as `Vector` objects
- **Cause:** a different return type from the database driver.
- **Fix:** convert with `.to_numpy()`.

### 10. Reloading the data failed with a primary-key conflict
- **Cause:** old runs' chunks were still in the table.
- **Fix:** delete other runs first, inside the same transaction.

### 11. Keyword search ranked "any-word" queries badly
- **Cause:** `ts_rank_cd` rewards words close together, which suits phrases, not any-word queries.
- **Fix:** switch to `ts_rank` (D44).

### 12. Hybrid search results were wrong after an edit
- **Cause:** two arguments to `hybrid_search` were swapped on the wrong lines.
- **Fix:** corrected lines 106 and 110.

### 13. HNSW returned too few results
- **Cause:** the default `hnsw.ef_search` (40) is below our `LIMIT 50`, so the index could return at most 40.
- **Fix:** `SET hnsw.ef_search = 100` on every connection (D45).

### 14. The reranker took about 10 s per question
- **Cause:** memory pressure on the Mac, 60 pairs per question, full precision.
- **Fix:** float16, VS Code excluding `.venv` and `data`, and only 20 pairs (D46).

---

## C. Setup, Git and GitHub

### 15. `docker-compose.yml` was empty
- **Fix:** wrote the compose file for Postgres + pgvector.

### 16. Docker didn't respond
- **Cause:** Colima (Docker's engine on the Mac) wasn't running.
- **Fix:** `colima start`.

### 17. A stray garbage line broke a script
- **Cause:** text typed by accident into a Python file.
- **Fix:** replaced the file with the clean version.

### 18. `git remote add` failed: "no such file or directory: repo-name"
- **Cause:** the instructions contained the placeholder `<repo-name>`; zsh reads `<` and `>` as file redirects.
- **Fix:** use the real repo name.
- **Lesson:** never paste placeholders with angle brackets into a shell.

### 19. `git push`: "Repository not found"
- **Cause:** the GitHub repo was created as `legal-rag-chatbot-v2.` (with a full stop at the end).
- **How found:** listed the account's repos and spotted the dot.
- **Fix:** renamed the repo on GitHub.

---

## D. Load testing

### 20. Locust page: "Safari can't connect to the server"
- **Cause:** Locust wasn't running; its page only exists while its terminal command runs.
- **Fix:** start Locust and keep that terminal open.

### 21. The load test looked impossibly fast (all answers under 0.2 s)
- **Cause:** only 3 questions repeated, so every answer came from the answer cache.
- **Fix:** use the 72 golden questions and empty the caches (`TRUNCATE answer_cache, search_cache, rewrite_cache`) before testing.
- **Lesson:** caches can hide the real performance.

### 22. Two users made each answer about 4× slower (finding, fix planned)
- **Saw:** 1 warm user 12 s; 2 users 30–39 s each; the first question after idle 41 s.
- **How found:** per-step times in `query_logs`: Claude was steady, but embed and rerank were 5–20× slower.
- **Cause:** both requests queue behind one model lock, plus the Mac swapping models out of memory after idle.
- **Fix (planned, D48):** warm-up at start, a batched model service or GPU, more API copies.

---

## E. Docker (Phase 2)

### 23. The CPU-only PyTorch rule was ignored
- **Saw:** after `uv lock`, `uv.lock` still had 73 NVIDIA entries.
- **Cause:** `uv` "install from here" rules only apply to packages listed directly; torch came indirectly through sentence-transformers.
- **Fix:** `uv add torch`, then the rule applied: NVIDIA entries 73 → 0, packages 138 → 120 (D49).

### 24. The API box crashed in a loop: "Could not import module legal_rag.api.main"
- **How found:** stopped the loop, imported the module directly inside the box, then listed file permissions inside the box.
- **Cause:** the box runs as a safe non-root user `app`, but newer source files were "owner only" (`rw-------`), so `app` couldn't read them.
- **First try:** `COPY --chmod=a+rX src ./src`. **Didn't work**: this Docker version silently ignored the symbolic form.
- **Fix:** `RUN chmod -R a+rX /app/src` right after copying the code.
- **Lesson:** don't let the image depend on the developer's file permissions; running as non-root is still right.

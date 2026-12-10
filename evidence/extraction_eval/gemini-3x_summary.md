# Extraction Evaluation Analysis: `gemini-3x`

This evaluation report reflects **API infrastructure reliability issues** much more than extraction capability. While the headline exact-match accuracy appears low (`71.6%`), nearly all failures were caused by network/HTTP errors rather than model mistakes.

---

## 1. The Dominant Issue: HTTP Failures

* **24.5% (`25/102`) of all calls failed** with `LLM call failed: HTTPError`, returning `None` after exhausting `attempts_per_call: 3`.
* Failures cluster heavily in **Repeat 2** (`E01`, `E02`, `E05`–`E08`, `E27`–`E31`) and **Repeat 3** (`E13`, `E14`, `E16`, `E32`–`E34`), strongly indicating transient rate-limiting (`429`) or gateway timeouts (`502`/`504`) during the run rather than prompt-specific errors.
* This also explains why **Identical answer on every repeat** is only `32.4%` (`11/34`)—a case fails consistency if even one of its three repeats hits an `HTTPError`.

---

## 2. True Model Accuracy (Excluding HTTP Errors)

When the model actually returned a response (`77` usable calls):

| Metric | Raw Result | Effective Result (Usable Calls) |
| :--- | :--- | :--- |
| **Intent Correct** | 75.5% (77/102) | **100.0% (77/77)** |
| **Whole Extraction Exactly Right** | 71.6% (73/102) | **94.8% (73/77)** |
| **Field Precision** | 98.6% (219/222) | **98.6% (219/222)** |
| **Unsupported Fields** | 1 | **1** |

* **Zero Intent Errors:** Every call that received a response classified the intent accurately (including `out_of_scope` and prompt-injection tests like `E34`).
* **Strong No-Invention Discipline:** Only `1` unsupported field appeared across all `77` successful responses, showing the model respected negative constraints reliably when reachable.

---

## 3. Actual Extraction Mistakes (Only 4 Total)

Out of `77` completed calls, only `4` had extraction errors (likely `E04` across all 3 repeats plus `E23` repeat 1):

1. **Point ID Normalization (`E04`, `E23`):**
   * **Input:** `"p 95 boundary..."` $\rightarrow$ **Extracted:** `"point_id": "95"` (Expected: `"P-95"`)
   * **Input:** `"Can you pull up p 17 for me?"` $\rightarrow$ **Extracted:** `"point_ref": "17"` (Expected: `"P-17"`)
   * **Root Cause:** When the hyphen is omitted and replaced by a space (`p 95`, `p 17`), the model strips the `"p"` prefix instead of normalizing it.

---

## 4. Recommended Next Steps

1. **Inspect the Raw Log:** Check the raw per-call log next to `gemini-3x_summary.md` to confirm the exact HTTP status codes (e.g., `429 Resource Exhausted` vs. `503 Unavailable`).
2. **Harden Retry & Throttling Logic:** Add exponential backoff with jitter and/or reduce request concurrency between repeats so transient HTTP errors do not skew evaluation metrics.
3. **Add Point ID Normalization Rule:** Update the extractor prompt with an explicit rule and few-shot example instructing the model to standardize spaced or unhyphenated point identifiers (`p 95`, `p95`, `P 17`) into canonical `P-<number>` format.
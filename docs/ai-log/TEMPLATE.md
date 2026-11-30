# AI-XXX: <short title>

- **Step:**                      (e.g. 5 – Basket service)
- **Activity:**                  A Code generation / B Completion / C Explanation / D Debugging / E Refactoring
- **Tool:**                      (Claude / Copilot / ChatGPT)
- **Date:**
- **Goal:**                      What functionality was wanted (FR / NFR / UC IDs)

## Prompt
(paste the prompt, or reference a screenshot in the appendix)

## Output
Summary of what the AI produced. Commit of unchanged output: `ai-raw: ...` <hash>

## Evaluation (Activity 4)
1. Technically correct?
2. Satisfies the intended functionality?
3. Consistent with the design (class diagram / ERD / data dictionary)?
4. Efficient and maintainable?
5. Security or reliability problems?

## Decision
Accepted / Modified / Rejected – what and why. Commit of human changes: `human: ...` <hash>

## Verification
How correctness was confirmed (tests run, own test added, code deliberately broken, docs checked, manual check).

<!-- Debugging (D) entries also record: original error -> info given to AI -> suggested fix -> actual fix -> how verified -->

# Codex Evidence Pack — DocExtract QC

> **How to use this file:** Fill in each stage with what *you actually
> did* in your Build with Codex session — prompts you gave, decisions
> you made, what you accepted/rejected from the model, and links to
> commits. Keep it honest: only claim Codex usage that really happened.
> Delete the italic prompts as you replace them with your notes.

**Project:** DocExtract QC — bulk PDF field extraction to Excel with QC flags
**Repo:** _<add your GitHub repo URL>_
**Live URL / runnable release:** _<add deployed URL, or "run locally per README">_
**Workshop date:** _<your session date>_
**Models used:** _<e.g. model name + reasoning effort per stage, if known>_

---

## 1. Understand

_What problem did you pick and why? Whose pain is it (e.g. the real
freelance job: ~9,000 policy PDFs → Excel)? What did you ask Codex to
research or clarify? What constraints did you set (never guess values,
flag instead)?_

- Problem statement:
- Target user:
- Key constraints:
- Codex prompts / outputs used:

## 2. Plan

_How did you break the build into steps? What did the plan look like
before writing code? Which parts did you ask Codex to plan vs decide
yourself?_

- Milestones:
- Order of implementation:
- Codex prompts / outputs used:

## 3. Design

_Architecture decisions: FastAPI + PyMuPDF + openpyxl, single-page UI
with no build step, two-sheet workbook (Extracted/Review), in-memory
job registry. What alternatives did you consider and reject, and why?
Attach or link any diagram/sketch._

- Architecture:
- Key trade-offs:
- Codex prompts / outputs used:

## 4. Build

_What got built, in what order? Link the commits. Where did Codex write
code, where did you write/edit by hand, and what did you change from
the model's first draft?_

- Features implemented:
- Commits:
- Codex prompts / outputs used:
- Manual changes to generated code:

## 5. Test

_How did you verify it works? (Sample PDFs with edge cases: missing
policy numbers, a duplicate, a scanned file, varied date formats;
end-to-end checks through the API.) What bugs did testing catch and
how were they fixed?_

- Test approach:
- Edge cases covered:
- Bugs found & fixed:
- Codex prompts / outputs used:

## 6. Review

_Did you review the code for correctness/security/quality? What did you
ask Codex to critique? What did you refactor after review (naming,
typing, docstrings, error paths)?_

- Review findings:
- Refactors made:
- Codex prompts / outputs used:

## 7. Deploy

_Where is it running (Render/Railway/local)? What config was needed
(start command, port, dependencies)? Link the live URL and note any
free-tier limits you hit._

- Platform:
- Start command:
- Live URL:
- Issues encountered:

## 8. Automate

_What did you automate or would automate next — CI running the test
script on push, scheduled batch jobs, OCR fallback for scanned PDFs,
webhook/email delivery of results? What did Codex help set up?_

- Automations in place:
- Planned next:
- Codex prompts / outputs used:

---

## Summary

_Three to five lines: what you built, what you learned about working
with Codex across the lifecycle, and what you would do differently._

# Final scoring and evidence checklist
Implementation coverage matrix: [SCORING-MATRIX.md](SCORING-MATRIX.md). Final audit and test results: [FINAL-RELEASE-AUDIT.md](FINAL-RELEASE-AUDIT.md).
Official rules: https://www.sarvam.ai/year-end-hackathon#points . Leaderboard points contribute 10% of final evaluation; project judging is distinct. Points below are potential only and subject to organizer validation; recheck rules before submission.

| Category | Potential | Evidence and action | Status |
|---|---:|---|---|
| Progress | 50 | Public repo, meaningful actual progress updates | Submit/verify |
| Products | 55 | 105B, Saaras, Bulbul (10 each); Translate, Prism, Document AI, Dictate, Token Factory (5 each) | Eight adapters with mocked tests; real use to verify |
| Languages | 20 | 10 Indian languages + English; live matrix and native validation | Core labels implemented; live pending |
| Streak | 5/eligible day + 15 bonus for five days | Real daily meaningful commits on eligible dates | Organizer check |
| Live link | 10 | Vercel sample URL and gated live backend if possible | Deployment required |
| Demo video | 10 | Record actual voice + confirmation + outcomes | Record/upload |
| README | 5 | Run, test, limits, architecture, demo | Included |
| Project score | 0–50 | Functionality, impact, originality, AI relevance, quality | Organizer judging |
| Social posts | 4/post, max 5/day | Distinct genuine posts and unique submitted links | Not posted here |
| Product feedback | 10 once | Reproducible genuine finding using own registration | Not submitted |

Do not sum as guaranteed score. No fake use, repeat spam, backdating, or attributed work by another person. Product credit depends on actual use and platform definition.

## Eight integrations and evidence
- Saaras: native/codemixed speech transcription.
- 105B: structured, reviewable extraction.
- Bulbul: spoken review/summary.
- Translate: display translation, never change ledger amounts.
- Prism: expense category inference with user approval.
- Document AI: synthetic receipt OCR, editable text and explicit payment type.
- Dictate: cleaned transcript with raw transcript comparison.
- Token Factory: independent Gemma model compares normalized transaction fields; never overwrites or saves.

Voice Agents, Content Studio and Cowork are not claimed. Voice Agents could support a separate guided phone/voice session with confirmation; Content Studio could create a multilingual tutorial; Cowork could support read-only synthetic reporting. Each requires its own platform access, real successful execution and proof before being selected; no paid plan is required by this release.

## Language evidence matrix
Run each of te-IN, hi-IN, ta-IN, kn-IN, ml-IN, bn-IN, mr-IN, gu-IN, od-IN, pa-IN, en-IN. Check native script, native/codemixed speech transcript, draft type and amount, question/clarification, audible correct amount, exact integer totals, manual fallback. All live rows are initially pending. Annotate date, test language, synthetic input, response status, latency, expected vs actual amount, reviewer, result and redacted screenshot. Include any failures. The automated test uses synthesized speech; actual human microphone recordings and native review are additional evidence.

## Final review criteria
- Show real small merchant workflow, not just chatbot.
- Demonstrate minimal reading flow in Telugu, plus manual fallback.
- Demonstrate safe transaction verification and correction; no hallucinated totals.
- Show architecture and actual product responses; compare AI agreement and disagreements.
- Show useful financial summaries, dues, insights and limitations.
- Share public repository, actual stable live link, recorded demo, test logs, and individual contributions.

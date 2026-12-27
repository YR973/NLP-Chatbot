# Change log

## M3 release (draft, not yet tagged)

**Default system unchanged.** `config.yaml` is the M2 final system, so every number in the M2 report still describes it.

### Added
- `scripts/trace_query.py`: prints one query's path through every stage (context, scope check, BM25, dense, rank fusion, reranker, clarification, confidence, sentence choice) and checks that the trace matches the real chatbot.
- `chunking.exclude_laws` (optional setting) and `configs/m3_no_law_changes.yaml`, which use it to leave the "Law changes 2026/27" pages (S1 pp. 167-194) out of the index.
- `ensure_sources` in `src/chatbot/data.py`: downloads missing source PDFs from IFAB's sites and checks their SHA-256.
- `chatbot_final.ipynb`: the M2 report plus a table of the later experiments (Section 7) and the M3 experiments (Section 13), run again from start to finish.
- This change log.

### Known issue found while rehearsing the demo
- **Superseded wording quoted as current law.** The "Law changes" pages print deleted wording struck through. Text extraction loses the strike line, so "Can a player wear jewellery?" is answered "forbidden" from p. 173, although Law 4 (p. 67) now permits safe, covered accessories.
- With `--config configs/m3_no_law_changes.yaml` the answer comes from p. 67. On dev, fully correct goes from 32 to 34 of 45, Recall@1 from 0.756 to 0.778 and MRR from 0.826 to 0.845. Two questions are within noise; the reason for the change is the wrong rule, not the score.
- Not run on the frozen test set, and not the default. Making it the default would change some scored test answers, which would then need new human scores.

### Known issues carried over from M2
- Rule R2 asks for clarification on some complete questions, e.g. "Is it legal to back-heel a penalty kick?" (Q045).
- Everyday words can miss the Laws' wording; quoted answers can be long or include a sentence that is not needed.

## M2 (2026-12-04 to 2026-12-05)
- `47e57a9` First version in this repository: data pipeline, retrieval, response logic, evaluation harness, experiments, report notebook.
- `143ca94` Line repair for interleaved PDF text (EC7), adopted after the first test run and disclosed in the report; experiments and the final test run repeated.
- `4fced2b`, `a81f69a` Scorer A's correctness scores, the T7 evidence check, contribution record and verification notes.
- `ba0c12c` Scorer B's scores, settled disagreements and appendices; test set frozen again only to record who checked each item.
- `24bf678`, `08a0e3a`, `d55aee1`, `2ccbbfa`, `5d9a293` Consistency fixes, names of the dev-set checkers, repository link.

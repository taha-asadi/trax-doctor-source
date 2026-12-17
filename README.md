# TRAX Doctor

**Taha Asadi · May–June 2026** · Python · FastAPI · Next.js · TypeScript

[![Read the TRAX Doctor case study](preview.jpg)](https://tahaasadi.com/lab/trax-doctor/)

[Case study](https://tahaasadi.com/lab/trax-doctor/) · [Scoring implementation](scorer.py) · [TRAX Studio](https://github.com/taha-asadi/trax-studio)

A session file shows what a producer arranged. A mixdown captures what came out of the speakers. I built Doctor to use both kinds of evidence without assuming they answer the same question.

## Follow a diagnosis

```mermaid
flowchart LR
  A[Ableton Live set] --> B[ProjectData]
  B --> C[Six scoring dimensions]
  D[Rendered audio] --> E[Audio features]
  C --> F[Analysis service]
  E --> F
  F --> G[Producer review]
```

1. [The parser](als_parser.py) reads session structure and MIDI information into a typed project representation.
2. [The scorer](scorer.py) weighs arrangement, harmony, groove, completion, complexity and mix. These are inspectable genre-informed heuristics. A high score is no guarantee of musical quality.
3. [Audio analysis](audio_analysis/) and [mixing](mixing/) examine rendered audio. A repeated clip may be muted, and a short clip may have a long audible tail.
4. [The analysis service](analyzer.py) prepares evidence for model-assisted feedback. The archived code selects Claude Sonnet 4.6. A model identifier describes the runtime dependency, not how the software was authored.

## Run a focused check

From the repository root with Python 3.11 or newer, these suites use synthetic inputs and require no API key.

```sh
python3 -m tests.test_frequency_balance
python3 -m tests.test_genre_mix_targets
python3 -m tests.test_genre_master_targets
```

The public snapshot passed 21, 193 and 214 assertions respectively. These checks exercise rules and target tables. They do not evaluate an LLM or prove the quality of a mix.

## Release boundaries

This is an engineering archive, not a hosted service. The original repository spans May 8 through June 9, 2026. The public export starts with fresh Git history. It includes the application source, SQL migrations, extraction logic, audio tools and frontend. The UI uses Inter in place of privately bundled font files.

The original reference library, third-party-derived patterns, source inventories, private fixtures, handoff materials and deployment settings are omitted. Features and historical tests that depend on those inputs require independently supplied data. The full backend requires external services and credentials. Review [requirements](requirements.txt) and the [frontend template](frontend/.env.example) before integration. Never point the prototype at production infrastructure.

## License

Original code © 2026 Taha Asadi, released under the [MIT License](LICENSE). Third-party dependencies retain their own terms. Website screenshots and portraits are excluded from the code license.

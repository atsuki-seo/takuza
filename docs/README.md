# Docs

This folder holds the documents that explain and record, but do not define. Nothing here is normative. When a document here needs to state a rule, the rule belongs in [specs/](../specs/), and the document links to it.

| Path | Holds |
| --- | --- |
| [architecture.md](architecture.md) | How the Takuza platform runs matches: components, match lifecycle, clocks and bots, spectators, client, creator tools, security, and scaling. |
| [decisions/tech-stack.md](decisions/tech-stack.md) | Why Rust and TypeScript, with the benchmark behind the choice. |
| [decisions/open-questions.md](decisions/open-questions.md) | Every provisional choice of the specs, with its status, reason, and alternatives. |
| [research/gaps/](research/gaps/) | The gap report of each stress game of draft 0.3, and the [summary](research/gaps/summary.md) that merges them by root cause. |
| [research/arena/](research/arena/) | The arena runs that settled the design forks of the gap summary. |
| [research/prior-art.md](research/prior-art.md) | Komaji's central concepts compared with Ludii, GDL, Regular Boardgames, and boardgame.io. |
| [research/interrogate-secrecy.md](research/interrogate-secrecy.md), [research/interrogate-determinism.md](research/interrogate-determinism.md) | The adversarial runs on hidden information and on determinism, with the probe and the fix of each finding. |

## What belongs here

- **Explanation.** How the parts fit together and why. Opinion and trade-offs are welcome here.
- **Decisions.** One entry per choice, with the alternatives and the spec section that the choice changed. A decision that changes later keeps its entry and gets a new status.
- **Guides.** Later, tutorials and how-to guides for game creators go to `docs/guides/`.

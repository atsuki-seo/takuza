# Takuza

Komaji is a language for writing board games. Takuza is the platform that runs them. "Write it in Komaji, play it on Takuza."

This repository holds the design, draft 0.3. Nothing here is implemented yet.

| Path | Contents |
| --- | --- |
| [specs/](specs/) | The normative documents. Start with [specs/komaji/SPEC.md](specs/komaji/SPEC.md). |
| [specs/komaji/](specs/komaji/) | The language: specification, grammar, checker, semantics, IR, view parts, custom part API. |
| [specs/takuza/](specs/takuza/) | The platform contracts: engine API, package format, client protocol, match record, versioning. |
| [docs/](docs/) | Explanations and decision records: architecture, implementation languages, open questions, and the research behind draft 0.3. |
| [examples/](examples/) | Sixteen reference games: six that shaped drafts 0.1 and 0.2, and ten stress games that tested draft 0.3. |
| [tools/](tools/) | Checks that keep the documents consistent, the research report checker, the probes, and the TLA+ model of the execution model. Run `tools/check.sh` and `tools/model/check.sh`. |
| [bench/interpreter/](bench/interpreter/) | The interpreter benchmark behind [docs/decisions/tech-stack.md](docs/decisions/tech-stack.md). |

## License

[MIT](LICENSE).

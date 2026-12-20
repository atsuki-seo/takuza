# Takuza

Komaji is a language for writing board games. Takuza is the platform that runs them. "Write it in Komaji, play it on Takuza."

This repository holds the design, draft 0.2. Nothing here is implemented yet.

| Path | Contents |
| --- | --- |
| [specs/](specs/) | The normative documents. Start with [specs/komaji/SPEC.md](specs/komaji/SPEC.md). |
| [specs/komaji/](specs/komaji/) | The language: specification, grammar, checker, semantics, IR, view parts, custom part API. |
| [specs/takuza/](specs/takuza/) | The platform contracts: engine API, package format, client protocol, match record, versioning. |
| [docs/](docs/) | Explanations and decision records: architecture, implementation languages, open questions. |
| [examples/](examples/) | Six reference games. |
| [tools/](tools/) | Checks that keep the documents consistent. Run `tools/check.sh`. |
| [bench/interpreter/](bench/interpreter/) | The interpreter benchmark behind [docs/decisions/tech-stack.md](docs/decisions/tech-stack.md). |

## License

[MIT](LICENSE).

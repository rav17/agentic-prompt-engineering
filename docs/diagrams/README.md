# Diagrams

Interactive architecture diagrams of this repository, generated with [Archify](https://github.com/tt-a1i/archify) (Apache-2.0). Each diagram is one offline HTML file: open it in a browser to pan, zoom, trace paths and read the source behind each component.

| Diagram | Shows | Source pinned to |
|---|---|---|
| [Capstone runtime](./capstone-runtime.html) | One request through the Strands or LangGraph app, the shared pipeline stages, `ToolGateway` and approvals, and the model backend switch (offline fake or metered live Bedrock) | commit `237d4e9` |

Every component cites the repository lines it is based on. Archify checked that those line ranges exist at the pinned commit. If the cited files change, the diagram can drift from the code: regenerate it.

## Regenerate

Archify is installed locally as a Kiro skill in `.kiro/skills/` (git-ignored). To install it, see the [Archify README](https://github.com/tt-a1i/archify/blob/main/README_EN.md). Then update `meta.repository.revision` in the `.architecture.json` file to the new commit, check the cited line ranges, and run:

```bash
node .kiro/skills/archify/bin/archify.mjs finalize architecture docs/diagrams/capstone-runtime.architecture.json docs/diagrams/capstone-runtime.html --repo-root . --quality showcase --out-dir .archify/receipts --json
```

`finalize` validates the file, renders the HTML, verifies the cited sources and runs a browser check. Set `ARCHIFY_UPDATE_CHECK_DISABLED=1` to stop its optional update check.

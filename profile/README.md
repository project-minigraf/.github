# Minigraf

Minigraf is an embedded bitemporal graph database that stores data in one file.

Add Minigraf to a Rust application to query a local graph and its history. No database server is required.

**[Try it in your browser →](https://minigraf-playground.vercel.app/)**

---

## What it does

```datalog
; Store facts with valid-time ranges
(transact [[:alice :works-at :acme  {:valid-from "2022-01-01"}]
           [:alice :works-at :globo {:valid-from "2024-06-01"}]])

; Ask what was true at any point in the past
(query [:find ?company
        :valid-at "2023-06-01"
        :where [?e :name "Alice"]
               [?e :works-at ?company]])
```

For each fact, Minigraf tracks when it was true and when it was recorded. You can query either time.

---

## Ecosystem

| Repo | Description |
|------|-------------|
| [minigraf](https://github.com/project-minigraf/minigraf) | Core library (Rust) |
| [minigraf-python](https://github.com/project-minigraf/minigraf-python) | Python bindings |
| [minigraf-node](https://github.com/project-minigraf/minigraf-node) | Node.js bindings |
| [minigraf-wasm](https://github.com/project-minigraf/minigraf-wasm) | Browser / WASI bindings |
| [minigraf-java](https://github.com/project-minigraf/minigraf-java) | JVM bindings |
| [minigraf-android](https://github.com/project-minigraf/minigraf-android) | Android bindings |
| [minigraf-swift](https://github.com/project-minigraf/minigraf-swift) | Swift / iOS bindings |
| [minigraf-c](https://github.com/project-minigraf/minigraf-c) | C bindings |
| [minigraf-playground](https://github.com/project-minigraf/minigraf-playground) | Browser playground |
| [minigraf-inspector](https://github.com/project-minigraf/minigraf-inspector) | `.graph` file inspector |
| [minigraf-visualizer](https://github.com/project-minigraf/minigraf-visualizer) | Time-travel visualizer |
| [minigraf-examples](https://github.com/project-minigraf/minigraf-examples) | Examples and cookbooks |
| [temporal_reasoning](https://github.com/project-minigraf/temporal_reasoning) | MCP server for AI agents |

---

## Links

- [Documentation](https://docs.rs/minigraf) · [crates.io](https://crates.io/crates/minigraf) · [Playground](https://minigraf-playground.vercel.app/) · [Changelog](https://github.com/project-minigraf/minigraf/blob/main/CHANGELOG.md)

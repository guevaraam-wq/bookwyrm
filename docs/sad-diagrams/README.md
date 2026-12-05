# SAD diagram manifest

The current diagrams model the feature baseline at `19d04e0eb`. Sources and their SVG renders are linked below. The historical source locations identify the revisions used for comparison and reuse.

| SAD section and figure | Source | Render | Provenance |
|---|---|---|---|
| 2 · System use cases | [use-cases.puml](use-cases.puml) | [SVG](use-cases.svg) | Extends the [original PlantUML](https://github.com/guevaraam-wq/bookwyrm/blob/cc0b0db85/docs/use-case-diagram.puml). |
| 2 · Bulk system sequence | [bulk-ssd.puml](bulk-ssd.puml) | [SVG](bulk-ssd.svg) | Uses the black-box convention from the [original SSDs](https://github.com/guevaraam-wq/bookwyrm/wiki/SSDs-and-Operation-Contracts). |
| 3 · Domain model | [domain-model.puml](domain-model.puml) | [SVG](domain-model.svg) | Reconciles the [original Mermaid model](https://github.com/guevaraam-wq/bookwyrm/blob/bd6086d25/docs/domain-model.md) with current model fields and relationships. |
| 3 · Bulk design classes | [bulk-design-classes.puml](bulk-design-classes.puml) | [SVG](bulk-design-classes.svg) | Based on the admin view, model, and provider classes. |
| 3 · Internal bulk interaction | [bulk-interaction.puml](bulk-interaction.puml) | [SVG](bulk-interaction.svg) | Based on `ConnectorSettings.post()` and `Connector.activate()` and `deactivate()`. |
| 3 · Later connector search | [search-interaction.puml](search-interaction.puml) | [SVG](search-interaction.svg) | Based on `connector_manager.search()` and `get_connectors()`. |
| 4 · Logical architecture | [Mermaid block in docs/logical-architecture.md](../logical-architecture.md) | [SVG](logical-architecture.svg) | Extends the [feature logical architecture](https://github.com/guevaraam-wq/bookwyrm/blob/e8ef36216/docs/logical-architecture.md). |
| 6 · Historical GoF class sketches | [Template Method](https://github.com/guevaraam-wq/bookwyrm/blob/fee2f5e5a/docs/a8-template-method.md), [Observer](https://github.com/guevaraam-wq/bookwyrm/blob/fee2f5e5a/docs/a8-observer.md), [Adapter](https://github.com/guevaraam-wq/bookwyrm/blob/fee2f5e5a/docs/a8-adapter.md), [Factory Method](https://github.com/guevaraam-wq/bookwyrm/blob/fee2f5e5a/docs/a8-factory-method.md) | Render in GitHub or with Mermaid | Historical coursework `main` sources. The Factory Method sketch shows a subset of the implemented creator classes. |
| 7 · Misuse cases | [security-misuse.puml](security-misuse.puml) | [SVG](security-misuse.svg) | Extends the A5 source at `f2423afb3` with bulk connector threats and controls. |
| 7 · Trust boundaries | [security-boundaries.puml](security-boundaries.puml) | [SVG](security-boundaries.svg) | Extends the A5 source at `644d3f7c3` using Compose, ingress, Django, and connector search. |
| 10 · Bulk activity | [bulk-activity.puml](bulk-activity.puml) | [SVG](bulk-activity.svg) | SAD addition based on the settings route, view, middleware, and transaction. |
| 10 · Connector state | [connector-state.puml](connector-state.puml) | [SVG](connector-state.svg) | SAD addition based on the Connector model and manual bulk actions. |
| 10 · Reading import activity | [reading-import-activity.puml](reading-import-activity.puml) | [SVG](reading-import-activity.svg) | SAD addition based on the CSV import view, importer, and job scheduling. |
| 10 · ReadThrough state | [readthrough-state.puml](readthrough-state.puml) | [SVG](readthrough-state.svg) | SAD addition based on model save behavior and shelf updates. |

## Regenerate from the repository root

For the PlantUML sources, use Java, PlantUML 1.2026.1 and Graphviz `dot` for class and use-case layout. Set the jar path to your local copy.

```sh
java -Djava.awt.headless=true -jar /path/to/plantuml-1.2026.1.jar \
  -tsvg docs/sad-diagrams/*.puml
```

The logical architecture SVG was rendered with Mermaid 10.9.3 in Chrome, using the neutral theme, native SVG text, and deterministic ID seed `bookwyrm-sad`. To regenerate with a configured Mermaid CLI, extract the fenced block and render it. Layout can vary with the Mermaid and browser versions and installed fonts.

```sh
awk '/^```mermaid/{capture=1;next} /^```/{if (capture) exit} capture' \
  docs/logical-architecture.md > /tmp/bookwyrm-logical-architecture.mmd
cat > /tmp/bookwyrm-mermaid-config.json <<'JSON'
{"theme":"neutral","deterministicIds":true,"deterministicIDSeed":"bookwyrm-sad","flowchart":{"htmlLabels":false}}
JSON
mmdc -c /tmp/bookwyrm-mermaid-config.json -i /tmp/bookwyrm-logical-architecture.mmd \
  -o docs/sad-diagrams/logical-architecture.svg
```

For a historical GoF diagram, open the pinned Markdown file on GitHub or extract its Mermaid block the same way. The original **finish-reading** and **import-reading** interaction sources are at [docs/interaction-finish-reading.md](https://github.com/guevaraam-wq/bookwyrm/blob/7e4152d2e/docs/interaction-finish-reading.md) and [docs/interaction-import-reading.md](https://github.com/guevaraam-wq/bookwyrm/blob/7e4152d2e/docs/interaction-import-reading.md). Their source remains in coursework history.

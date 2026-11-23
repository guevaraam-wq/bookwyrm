# BookWyrm Logical Architecture — Bulk Connector Management

Updated from the earlier CSCI 360 logical architecture diagram in `main:docs/logical-architecture.md`. The highlighted feature path adds bulk connector management while preserving the existing layers.

```mermaid
flowchart TD
    UI["Presentation Layer<br/>bookwyrm/templates<br/>bookwyrm/static"]
    VIEWS["Controller / View Layer<br/>bookwyrm/views"]
    FORMS["Form / Input Layer<br/>bookwyrm/forms"]
    SERVICES["Application / Supporting Components<br/>bookwyrm/importers<br/>bookwyrm/connectors<br/>bookwyrm/utils"]
    MODELS["Domain / Data Layer<br/>bookwyrm/models"]
    DB[("Database")]
    EXTERNAL["External Book / Federation Services"]

    UI --> VIEWS
    VIEWS --> FORMS
    VIEWS --> SERVICES
    VIEWS --> MODELS
    FORMS --> MODELS
    SERVICES --> MODELS
    MODELS --> DB
    SERVICES --> EXTERNAL

    BULKUI["Bulk selection form<br/>Settings → Connectors"]
    BULKVIEW["ConnectorSettings.post()<br/>permission checks and validation"]
    TX["Atomic transaction<br/>lock selected Connector rows"]
    CONNECTOR["Connector model<br/>activate() / deactivate()"]

    UI --> BULKUI
    BULKUI --> BULKVIEW
    BULKVIEW --> TX
    TX --> CONNECTOR
    CONNECTOR --> DB
    BULKVIEW -->|"success redirect / error feedback"| UI

    classDef feature fill:#e4f2ff,stroke:#2865a8,color:#123759,stroke-width:2px;
    class BULKUI,BULKVIEW,TX,CONNECTOR feature;
```

The bulk form is defined in the existing settings templates. `ConnectorSettings.post()` in `bookwyrm/views/admin/connectors.py` validates the submitted action and IDs and relies on the existing authorization and CSRF protections. The transaction verifies and locks the selected records before calling the existing `Connector` model methods. Search uses the persisted connector state through the existing connector-management path. No database schema or external service changes are needed.

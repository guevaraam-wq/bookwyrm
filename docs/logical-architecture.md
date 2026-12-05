# BookWyrm Logical Architecture — Bulk Connector Management

Updated from the earlier CSCI 360 logical architecture diagram in `main:docs/logical-architecture.md`. The highlighted feature path places the administrator workflow within the existing layers. The search path consumes the committed connector state in a later operation.

```mermaid
flowchart TD
    UI["Presentation Layer<br/>bookwyrm/templates<br/>bookwyrm/static"]
    VIEWS["Controller / View Layer<br/>bookwyrm/views"]
    FORMS["Form / Input Layer<br/>bookwyrm/forms"]
    SERVICES["Application / Supporting Components<br/>bookwyrm/importers<br/>bookwyrm/connectors<br/>bookwyrm/utils"]
    MODELS["Domain / Data Layer<br/>bookwyrm/models"]
    DB[("PostgreSQL")]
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
    BULKVIEW["ConnectorSettings.post()<br/>authenticated instance-settings access"]
    VALIDATION["BulkConnectorForm<br/>action and ID validation"]
    TX["Atomic transaction<br/>lock selected Connector rows"]
    CONNECTOR["Connector model<br/>activate() / deactivate()"]
    SEARCH["connector_manager.search()<br/>get_connectors() selects eligible rows"]

    UI --> BULKUI
    BULKUI --> BULKVIEW
    BULKVIEW --> VALIDATION
    BULKVIEW -->|after validation| TX
    TX --> CONNECTOR
    CONNECTOR --> DB
    SERVICES --> SEARCH
    SEARCH -->|reads committed state| DB
    SEARCH -->|searches eligible providers| EXTERNAL
    BULKVIEW -->|"success redirect / error feedback"| UI

    classDef feature fill:#e4f2ff,stroke:#2865a8,color:#123759,stroke-width:2px;
    class BULKUI,BULKVIEW,VALIDATION,TX,CONNECTOR feature;
```

The bulk form is defined in the existing settings templates. `ConnectorSettings.post()` in `bookwyrm/views/admin/connectors.py` validates the submitted action and IDs and relies on the existing authorization and CSRF protections. The transaction verifies and locks the selected records before calling the existing `Connector` model methods. Search uses the persisted connector state through the existing connector-management path. Bulk submission makes no provider request. The later connector search manages provider calls after it reads the committed state.

# KMDS Workbench - Architecture Specification

## Component Architecture

* **Runtime Engine:** Python 3.13 isolated via `uv` package workspaces utilizing native `rdflib` data structures.
* **UI Layer:** Single Page Application (SPA) built using Dash with `dash-bootstrap-components` (DBC) for enterprise layout cards.
* **State Management:** Declarative, non-blocking asynchronous state engine (`dcc.Store`) storing parsed ontology components cleanly as JSON arrays.
* **Component Framework:** Enterprise data table grid featuring a 75% proportional column layout with automated vertical vertical cell auto-scaling configurations.

## Data Flow Pipeline

1. **Ingestion Layout:** Application initializes with an empty base graph (`rdflib.Graph()`) and a blank data grid presentation layer.
2. **File Stream Processing:** Dropping an OWL/XML file passes base64 byte arrays into an in-memory `io.BytesIO` decoder wrapper.
3. **Semantic Scraper Engine:** Python native triple loops match exact fragment property signatures (`finding` and `_type`) independently of prefix or file paths.
4. **Transaction Context:** Selecting a row index passes hidden node URIs (`id`) into a transaction configuration workspace.
5. **State Mutation:** Clicking 'OK' targets matching node predicates directly inside the global `active_graph` container, updating literal text fields with precise string data-type declarations.

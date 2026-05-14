import io
import base64
import dash
from dash import html, dcc, dash_table, Input, Output, State, ctx
import dash_bootstrap_components as dbc
from rdflib import Graph, Literal, RDF, URIRef, XSD

# ---------------------------------------------------------------------------
# 1. ONTOLOGY PARSER ENGINE
# ---------------------------------------------------------------------------
OBSERVATION_TYPES = [
    "Data Quality Observation",
    "Feature Engineering Observation",
    "Modeling Choice Observation",
    "Model Selection Observation",
    "Exploratory Observation",
    "Model Selection Setup Description",
    "Relevance Observation",
    "Experimental Observation",
    "Experimental Conjecture",
    "Hypothesis Statement"
]

def fetch_graph_records(g: Graph) -> list:
    """
    Extracts text narratives using strict target matching.
    Prevents partial string property collisions with integer properties.
    """
    records = []
    found_subjects = set()

    for s, p, o in g:
        p_str = str(p)
        prop_name = p_str.split("#")[-1].split("/")[-1]
        if prop_name == "finding":
            found_subjects.add(s)

    for subj in found_subjects:
        text_val = ""
        type_val = "Exploratory Observation"
        
        for _, p, o in g.triples((subj, None, None)):
            p_str = str(p)
            prop_name = p_str.split("#")[-1].split("/")[-1]
            
            if prop_name == "finding":
                text_val = str(o)
            elif "type" in prop_name.lower() and prop_name.lower() != "type":
                extracted_type = str(o)
                if "#" in extracted_type:
                    extracted_type = extracted_type.split("#")[-1]
                elif "/" in extracted_type:
                    extracted_type = extracted_type.split("/")[-1]
                type_val = extracted_type

        if text_val:
            records.append({
                "id": str(subj),  
                "observation": text_val,
                "observation_type": type_val
            })
            
    return records

active_graph = Graph()

# ---------------------------------------------------------------------------
# 2. DYNAMIC ENTERPRISE DASH LAYOUT CONFIGURATION WITH TEXT WRAPPING
# ---------------------------------------------------------------------------
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
app.title = "KMDS Knowledge Graph Workbench"

app.layout = dbc.Container([
    # Enterprise Banner Header
    dbc.Row([
        dbc.Col([
            html.H2("KMDS Knowledge Graph Workbench", className="text-white bg-dark p-3 rounded-bottom shadow-sm"),
            html.P("Enterprise OWL Ontology & Data Science Observation Editor", className="text-muted ms-2")
        ], width=12)
    ], className="mb-4"),

    # File Control Panel Section
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Ontology Workspace Configuration", className="font-weight-bold"),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            dcc.Upload(
                                id='upload-rdf',
                                children=html.Div([
                                    'Drag & Drop or ',
                                    html.A('Select RDF/XML File', className="text-primary font-weight-bold")
                                ]),
                                style={
                                    'width': '100%', 'height': '60px', 'lineHeight': '60px',
                                    'borderWidth': '2px', 'borderStyle': 'dashed',
                                    'borderRadius': '5px', 'textAlign': 'center', 'backgroundColor': '#fafafa'
                                },
                                multiple=False
                            )
                        ], width=7),
                        dbc.Col([
                            html.Div([
                                html.Small("Active Workspace File Target:", className="text-muted d-block"),
                                html.Strong("No File Loaded", id="workspace-status", className="text-secondary d-block"),
                                html.Small("Triples parsed: 0 | UI Matches: 0", id="workspace-metrics", className="text-muted")
                            ], className="p-2 border rounded bg-light height-100")
                        ], width=5)
                    ])
                ])
            ], className="shadow-sm mb-4")
        ], width=12)
    ]),

    # Main Grid Layout Panel
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Knowledge Base Entries", className="font-weight-bold bg-light"),
                dbc.CardBody([
                    dash_table.DataTable(
                        id='kmds-table',
                        columns=[
                            {"name": "Observation", "id": "observation"},
                            {"name": "Observation Type", "id": "observation_type"}
                        ],
                        data=[],
                        row_selectable='single',
                        selected_rows=[],
                        
                        # WRAPPING ENGINE: Forces table cells to break text blocks onto new lines dynamically
                        style_cell={
                            'textAlign': 'left',
                            'padding': '12px',
                            'fontFamily': 'Segoe UI, Helvetica, Arial, sans-serif',
                            'whiteSpace': 'normal',      # Overrides standard overflow clip properties
                            'height': 'auto'             # Allows rows to scale vertically based on text density
                        },
                        style_header={
                            'backgroundColor': '#f8f9fa',
                            'fontWeight': 'bold',
                            'borderBottom': '2px solid #dee2e6'
                        },
                        style_data_conditional=[
                            {'if': {'row_index': 'odd'}, 'backgroundColor': '#fcfcfc'}
                        ],
                        
                        # COLUMN WEIGHTS: Prevents the observation type dropdown from crowding narrative room
                        style_cell_conditional=[
                            {
                                'if': {'column_id': 'observation'},
                                'width': '75%',          # Allocates dominant layout share to your observation text
                                'maxWidth': '600px'      # Restricts expansion to trigger clean wrapping behaviors
                            },
                            {
                                'if': {'column_id': 'observation_type'},
                                'width': '25%'
                            }
                        ]
                    )
                ])
            ], className="shadow-sm")
        ], width=12)
    ]),

    dcc.Store(id='kb-store', data=[]),

    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Modify KMDS Observation Entity")),
        dbc.ModalBody([
            dbc.Form([
                html.Div([
                    dbc.Label("Observation Text", html_for="edit-text"),
                    dbc.Textarea(id="edit-text", rows=4, className="mb-3")
                ]),
                html.Div([
                    dbc.Label("Observation Type", html_for="edit-type"),
                    dcc.Dropdown(
                        id="edit-type",
                        options=[{"label": t, "value": t} for t in OBSERVATION_TYPES],
                        className="mb-3"
                    )
                ]),
                dcc.Input(id="edit-id", type="hidden")
            ])
        ]),
        dbc.ModalFooter([
            dbc.Button("Cancel", id="btn-cancel", color="secondary", className="me-2"),
            dbc.Button("OK", id="btn-ok", color="primary")
        ])
    ], id="edit-modal", is_open=False, backdrop="static", size="lg")
], fluid=True)

# ---------------------------------------------------------------------------
# 3. INTERACTIVE REACTIVE WORKFLOWS (CALLBACKS)
# ---------------------------------------------------------------------------

@app.callback(
    Output("edit-modal", "is_open"),
    Output("edit-text", "value"),
    Output("edit-type", "value"),
    Output("edit-id", "value"),
    Input("kmds-table", "selected_rows"),
    State("kmds-table", "data"),
    prevent_initial_call=True
)
def toggle_and_populate_modal(selected_rows, table_data):
    if not selected_rows:
        return False, "", "", ""
    
    target_row = table_data[selected_rows[0]]
    return True, target_row["observation"], target_row["observation_type"], target_row["id"]


@app.callback(
    Output("kb-store", "data"),
    Output("kmds-table", "selected_rows"),
    Output("workspace-status", "children"),
    Output("workspace-status", "className"),
    Output("workspace-metrics", "children"),
    Input("upload-rdf", "contents"),
    Input("btn-ok", "n_clicks"),
    Input("btn-cancel", "n_clicks"),
    State("upload-rdf", "filename"),
    State("edit-id", "value"),
    State("edit-text", "value"),
    State("edit-type", "value"),
    prevent_initial_call=False
)
def manage_graph_state(upload_contents, ok_clicks, cancel_clicks, filename, entry_id, text, obs_type):
    global active_graph
    trigger_id = ctx.triggered_id if ctx.triggered_id else ""

    if trigger_id == "upload-rdf" and upload_contents:
        try:
            content_type, content_string = upload_contents.split(',')
            decoded = base64.b64decode(content_string)
            
            new_graph = Graph()
            new_graph.parse(io.BytesIO(decoded), format="xml")
            active_graph = new_graph
            
            parsed_records = fetch_graph_records(active_graph)
            status_text = f"Loaded: {filename}"
            status_class = "text-success"
            metrics = f"Triples parsed: {len(active_graph)} | UI Matches: {len(parsed_records)}"
            
            return parsed_records, [], status_text, status_class, metrics
        except Exception as e:
            return [], [], f"Parsing Error: {str(e)}", "text-danger", "Triples parsed: 0 | UI Matches: 0"

    if trigger_id == "btn-ok" and entry_id:
        subject = URIRef(entry_id)
        
        finding_predicates = [p for _, p, _ in active_graph.triples((subject, None, None)) if str(p).split("#")[-1].split("/")[-1] == "finding"]
        if finding_predicates:
            for pred in finding_predicates:
                active_graph.remove((subject, pred, None))
                active_graph.add((subject, pred, Literal(text, datatype=XSD.string)))
        else:
            active_graph.add((subject, URIRef("#finding"), Literal(text, datatype=XSD.string)))
        
        type_predicates = [p for _, p, _ in active_graph.triples((subject, None, None)) if "type" in str(p).split("#")[-1].split("/")[-1].lower() and str(p).split("#")[-1].split("/")[-1].lower() != "type"]
        if type_predicates:
            for pred in type_predicates:
                active_graph.remove((subject, pred, None))
                active_graph.add((subject, pred, Literal(obs_type, datatype=XSD.string)))
        
        label = f"Modified: {filename}" if filename else "Modified: In-Memory Storage"
        style = "text-success" if filename else "text-warning"
        parsed_records = fetch_graph_records(active_graph)
        metrics = f"Triples parsed: {len(active_graph)} | UI Matches: {len(parsed_records)}"
        return parsed_records, [], label, style, metrics

    parsed_records = fetch_graph_records(active_graph)
    label = f"Loaded: {filename}" if filename else "No File Loaded"
    style = "text-success" if filename else "text-secondary"
    metrics = f"Triples parsed: {len(active_graph)} | UI Matches: {len(parsed_records)}"
    return parsed_records, [], label, style, metrics


@app.callback(
    Output("kmds-table", "data"),
    Input("kb-store", "data")
)
def sync_table_view(stored_data):
    return stored_data if stored_data is not None else dash.no_update


if __name__ == "__main__":
    app.run(debug=True)

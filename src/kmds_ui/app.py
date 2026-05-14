import dash
from dash import dcc, html, Input, Output, State, dash_table
import dash_bootstrap_components as dbc
from kmds_ui.graph_service import KMDSGraphService

# Initialize runtime engine service instance
graph_service = KMDSGraphService()

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    title="KMDS Workbench"
)

app.layout = dbc.Container([
    dbc.Row([
        dbc.Col(html.H1("KMDS Workbench", className="text-primary my-3"), width=12)
    ]),
    
    dbc.Row([
        dbc.Col(dbc.Card([
            dbc.CardBody([
                html.H5("Diagnostic Indicators", className="card-title"),
                html.Div(id="metric-triples-count", children="Total Graph Triples: 0", className="text-muted"),
                html.Div(id="metric-rows-count", children="Loaded Observation Rows: 0", className="text-muted")
            ])
        ], className="mb-3"), width=12)
    ]),
    
    dbc.Row([
        dbc.Col(
            dcc.Upload(
                id='upload-owl-data',
                children=html.Div(['Drag and Drop or ', html.A('Select OWL/XML File')]),
                style={
                    'width': '100%', 'height': '60px', 'lineHeight': '60px',
                    'borderWidth': '1px', 'borderStyle': 'dashed',
                    'borderRadius': '5px', 'textAlign': 'center', 'margin': '10px 0'
                },
                multiple=False
            ),
            width=12
        )
    ]),
    
    dbc.Row([
        dbc.Col([
            dash_table.DataTable(
                id='observation-grid',
                columns=[
                    {"name": "Observation Type", "id": "obs_type", "type": "text"},
                    {"name": "Observation Narrative", "id": "observation", "type": "text"}
                ],
                data=[],
                row_selectable='single',
                selected_rows=[],
                style_cell={"textAlign": "left", "padding": "10px", "whiteSpace": "normal", "height": "auto"},
                style_cell_conditional=[
                    {"if": {"column_id": "obs_type"}, "width": "25%", "color": "#2c3e50", "fontWeight": "bold"},
                    {"if": {"column_id": "observation"}, "width": "75%"}
                ],
                style_table={'overflowX': 'auto'},
                page_size=10
            )
        ], width=12)
    ]),
    
    dcc.Store(id='transaction-state-cache', data=[]),
    
    # Track internal mutations to force grid cache updates seamlessly
    dcc.Store(id='internal-mutation-trigger', data=0),
    
    # Track the active filename dynamically across browser sessions
    dcc.Store(id='active-filename-tracker', data="kmds_mutated_workspace.owl"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Modify Observation Context")),
        dbc.ModalBody([
            html.Div(id="modal-node-uri-display", style={"display": "none"}),
            
            html.Label("Observation Type Class:", className="fw-bold text-dark mb-1"),
            dcc.Dropdown(
                id="modal-node-type-dropdown", 
                options=[], 
                placeholder="Select Observation Sub-Class...",
                className="mb-3"
            ),
            
            html.Label("Literal Text Content Overwrite Narrative:", className="fw-bold text-dark mb-1"),
            dcc.Textarea(id="modal-narrative-input", style={"width": "100%", "height": "120px"})
        ]),
        dbc.ModalFooter([
            dbc.Button("Cancel", id="btn-modal-cancel", className="ms-auto", color="secondary"),
            dbc.Button("OK", id="btn-modal-submit", color="primary")
        ])
    ], id="transaction-modal", is_open=False, size="lg"),
    
    dbc.Row([
        dbc.Col([
            dbc.Button("Export KMDS Graph State", id="btn-graph-export", color="success", className="my-3"),
            dcc.Download(id="download-graph-serialized")
        ], width=12)
    ])
], fluid=True)


# Synchronized Master Callback: Re-runs parsing engine layout on both uploads and successful edits
@app.callback(
    [Output('transaction-state-cache', 'data'),
     Output('metric-triples-count', 'children'),
     Output('metric-rows-count', 'children'),
     Output('active-filename-tracker', 'data')],
    [Input('upload-owl-data', 'contents'),
     Input('internal-mutation-trigger', 'data')],
    [State('upload-owl-data', 'filename'),
     State('active-filename-tracker', 'data')]
)
def handle_owl_ingestion(file_contents, mutation_counter, uploaded_filename, current_tracked_filename):
    if not file_contents:
        return [], "Total Graph Triples: 0", "Loaded Observation Rows: 0", "kmds_mutated_workspace.owl"
    
    ctx = dash.callback_context
    trigger_component = ctx.triggered_id
    
    # Track filename state when a user performs a fresh data upload sequence
    target_filename = current_tracked_filename
    if trigger_component == 'upload-owl-data':
        graph_service.load_graph_from_base64(file_contents)
        if uploaded_filename:
            target_filename = uploaded_filename
        
    triples_total = len(graph_service.active_graph)
    extracted_records = graph_service.extract_observation_records()
    
    return (
        extracted_records, 
        f"Total Graph Triples: {triples_total}", 
        f"Loaded Observation Rows: {len(extracted_records)}",
        target_filename
    )


@app.callback(
    Output('observation-grid', 'data'),
    [Input('transaction-state-cache', 'data')]
)
def synchronise_grid_presentation(cached_records):
    return cached_records if cached_records else []


@app.callback(
    [Output('transaction-modal', 'is_open'),
     Output('modal-node-uri-display', 'children'),
     Output('modal-node-type-dropdown', 'options'),
     Output('modal-node-type-dropdown', 'value'),
     Output('modal-narrative-input', 'value'),
     Output('observation-grid', 'selected_rows'),
     Output('internal-mutation-trigger', 'data')],
    [Input('observation-grid', 'selected_rows'),
     Input('btn-modal-cancel', 'n_clicks'),
     Input('btn-modal-submit', 'n_clicks')],
    [State('observation-grid', 'data'),
     State('modal-narrative-input', 'value'),
     State('modal-node-uri-display', 'children'),
     State('internal-mutation-trigger', 'data')]
)
def manage_modal_transaction_context(selected_indexes, cancel_clicks, submit_clicks, grid_data, updated_text, current_uri, mutation_counter):
    ctx = dash.callback_context
    if not ctx.triggered:
        return False, "", [], None, "", [], mutation_counter
    
    trigger_component = ctx.triggered_id
    
    unique_types = sorted(list(set(row.get('obs_type', 'Observation') for row in grid_data))) if grid_data else []
    dropdown_options = [{"label": t, "value": t} for t in unique_types]
    
    if trigger_component == 'observation-grid' and selected_indexes is not None and len(selected_indexes) > 0:
        # Fixed array index extraction logic mapping
        target_row = grid_data[selected_indexes[0]]
        chosen_type = target_row.get('obs_type', 'Observation')
        
        return (
            True, 
            target_row['id'], 
            dropdown_options,
            chosen_type, 
            target_row['observation'], 
            selected_indexes,
            mutation_counter
        )
        
    if trigger_component == 'btn-modal-submit' and current_uri:
        graph_service.update_node_literal(current_uri, updated_text)
        return False, "", dropdown_options, None, "", [], mutation_counter + 1
        
    return False, "", dropdown_options, None, "", [], mutation_counter


# Dynamically matches download execution filename target settings
@app.callback(
    Output('download-graph-serialized', 'data'),
    [Input('btn-graph-export', 'n_clicks')],
    [State('active-filename-tracker', 'data')],
    prevent_initial_call=True
)
def execute_graph_state_serialization(export_clicks, filename_to_use):
    if not export_clicks:
        return dash.no_update
        
    serialized_payload = graph_service.serialize_to_xml()
    return dcc.send_string(serialized_payload, filename=filename_to_use)

def main():
    """Runtime entry point for the packaged command line interface wrapper."""
    # Run server locally on standard port 8050
    app.run(debug=True, host="127.0.0.1", port=8050)

if __name__ == '__main__':
    main()
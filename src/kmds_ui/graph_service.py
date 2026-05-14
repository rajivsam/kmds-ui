import os
from typing import List, Dict, Any
from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.plugins.sparql import prepareQuery

# Define Core Ontological Namespaces
KMDS = Namespace("kmds.org")
EX = Namespace("example.org")

class KMDSGraphService:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.graph = Graph()
        self.load_graph()

    def load_graph(self) -> None:
        """Initializes or loads the RDF file from disk."""
        if os.path.exists(self.filepath):
            # Supports XML serialization typical of .rdf or .owl files
            self.graph.parse(self.filepath, format="xml")
        else:
            self.graph.bind("kmds", KMDS)
            self.graph.bind("ex", EX)
            self.serialize_to_disk()

    def serialize_to_disk(self) -> None:
        """Persists graph modifications back to disk transactionally."""
        self.graph.serialize(destination=self.filepath, format="xml")

    def fetch_observations(self) -> List[Dict[str, str]]:
        """Executes a performance-optimized SPARQL query for the UI grid."""
        query = prepareQuery(
            """
            SELECT ?id ?observation ?type WHERE {
                ?id rdf:type kmds:ObservationNode ;
                    kmds:hasObservationText ?observation ;
                    kmds:hasObservationType ?type .
            }
            """,
            initNs={"rdf": RDF, "kmds": KMDS}
        )
        
        results = self.graph.query(query)
        return [
            {
                "id": str(row.id),
                "Observation": str(row.observation),
                "Observation Type": str(row.type)
            }
            for row in results
        ]

    def update_observation_node(self, node_id: str, text: str, obs_type: str) -> bool:
        """Mutates graph triples using safe subject targeting."""
        subject = URIRef(node_id)
        
        # Verify node existence before processing updates
        if (subject, RDF.type, KMDS.ObservationNode) not in self.graph:
            return False
            
        # Target specific structural attributes to clear out dated values
        self.graph.remove((subject, KMDS.hasObservationText, None))
        self.graph.remove((subject, KMDS.hasObservationType, None))
        
        # Inject updated literal assertions
        self.graph.add((subject, KMDS.hasObservationText, Literal(text)))
        self.graph.add((subject, KMDS.hasObservationType, Literal(obs_type)))
        
        self.serialize_to_disk()
        return True

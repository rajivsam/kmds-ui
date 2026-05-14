import io
import base64
import re
from rdflib import Graph, URIRef, Literal, RDF

class KMDSGraphService:
    """
    Decoupled graph management service coordinating state changes, 
    prefix-agnostic parsing, and disk serialization workflows.
    """
    def __init__(self):
        self.active_graph = Graph()

    def load_graph_from_base64(self, contents: str) -> int:
        """
        Parses a base64 encoded OWL/XML payload into an active in-memory graph.
        Returns total parsed triple metrics for UI presentation indicators.
        """
        if not contents:
            return 0
        
        content_type, content_string = contents.split(',')
        decoded_bytes = base64.b64decode(content_string)
        
        self.active_graph = Graph()
        self.active_graph.parse(io.BytesIO(decoded_bytes), format="xml")
        return len(self.active_graph)

    def _sanitize_narrative(self, raw_text: str) -> str:
        """
        Strips out HTML tags, markdown structural tokens, and excessive spaces.
        """
        if not raw_text:
            return ""
        clean_text = re.sub(r'<[^>]+>', '', raw_text)
        clean_text = re.sub(r'#+\s*|\[|\]|\([^)]+\)', '', clean_text)
        clean_text = re.sub(r'\s+', ' ', clean_text)
        return clean_text.strip()

    def extract_observation_records(self) -> list:
        """
        Prefix-agnostic scraper engine. Correctly extracts typed named individuals
        and maps domain classification tokens accurately by inspecting all type attributes.
        """
        records = []
        
        for subject, predicate, obj in self.active_graph:
            pred_string = str(predicate)
            
            if pred_string.endswith("#finding") or pred_string.endswith("/finding"):
                subject_uri_str = str(subject)
                raw_narrative = str(obj)
                
                if not any(r['id'] == subject_uri_str for r in records):
                    type_strings = [str(t) for t in self.active_graph.objects(subject=subject, predicate=RDF.type)]
                    filtered_types = [t for t in type_strings if not t.endswith("#NamedIndividual")]
                    chosen_type_uri = filtered_types[0] if filtered_types else (type_strings[0] if type_strings else "Observation")
                    
                    raw_type_str = str(chosen_type_uri)
                    obs_type = raw_type_str.split('#')[-1] if '#' in raw_type_str else raw_type_str.split('/')[-1]
                    sanitized_text = self._sanitize_narrative(raw_narrative)
                    
                    if sanitized_text:
                        records.append({
                            "id": subject_uri_str,
                            "obs_type": obs_type,
                            "observation": sanitized_text
                        })
                        
        return records

    def update_node_literal(self, node_id: str, new_text: str) -> bool:
        """
        Executes strict transaction context updates inside the global active graph.
        Targets matching node predicates directly to overwrite literals.
        """
        subject_ref = URIRef(node_id)
        target_predicate = None
        
        for p, o in self.active_graph.predicate_objects(subject=subject_ref):
            p_str = str(p)
            if p_str.endswith("#finding") or p_str.endswith("/finding"):
                target_predicate = p
                break
                
        if target_predicate:
            self.active_graph.remove((subject_ref, target_predicate, None))
            self.active_graph.add((subject_ref, target_predicate, Literal(new_text)))
            return True
        return False

    def serialize_to_xml(self) -> str:
        """
        Serializes current mutated rdflib state into an XML string configuration.
        """
        return self.active_graph.serialize(format="xml")

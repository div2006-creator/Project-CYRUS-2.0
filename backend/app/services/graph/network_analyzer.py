"""NetworkX graph construction, centrality analytics, neighbor lookup, and shortest paths."""

from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import networkx as nx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Entity, EntityMention, EvidenceItem, ExtractedArtifact, Relationship
from app.services.case_service import get_case_or_404


def _build_nx_graph(
    entities: List[Entity],
    relationships: List[Relationship],
    *,
    include_inferred: bool = True,
) -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    for ent in entities:
        g.add_node(
            str(ent.id),
            entity_type=ent.entity_type,
            display_label=ent.display_label,
            canonical_value=ent.canonical_value,
            confidence_score=ent.confidence_score,
        )

    for rel in relationships:
        if not include_inferred and rel.classification != "OBSERVED":
            continue
        g.add_edge(
            str(rel.source_entity_id),
            str(rel.target_entity_id),
            key=str(rel.id),
            relationship_id=str(rel.id),
            relationship_type=rel.relationship_type,
            classification=rel.classification,
            evidence_id=str(rel.evidence_id),
            artifact_id=str(rel.artifact_id) if rel.artifact_id else None,
            event_timestamp=rel.event_timestamp.isoformat() if rel.event_timestamp else None,
            confidence_score=rel.confidence_score,
        )
    return g


def get_case_graph(
    db: Session,
    *,
    case_id: UUID,
    include_inferred: bool = True,
    entity_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Return NetworkX-enriched nodes, edges, centrality metrics, and cluster stats."""
    get_case_or_404(db, case_id)

    entities = list(db.scalars(select(Entity).where(Entity.case_id == case_id)).all())
    rels_rows = list(
        db.execute(
            select(Relationship, EvidenceItem.evidence_number, EvidenceItem.original_filename)
            .join(EvidenceItem, Relationship.evidence_id == EvidenceItem.id)
            .where(Relationship.case_id == case_id)
            .order_by(Relationship.created_at.asc())
        ).all()
    )
    relationships = [r for r, _, _ in rels_rows]
    ev_lookup = {r.id: (ev_num, fname) for r, ev_num, fname in rels_rows}

    mention_counts: Dict[UUID, Tuple[int, int]] = {}
    for ent in entities:
        rows = list(
            db.scalars(select(EntityMention.evidence_id).where(EntityMention.entity_id == ent.id)).all()
        )
        mention_counts[ent.id] = (len(rows), len(set(rows)))

    g = _build_nx_graph(entities, relationships, include_inferred=include_inferred)

    # Compute centrality on simplified undirected graph view
    simple_u = nx.Graph(g)
    deg_cent = nx.degree_centrality(simple_u) if simple_u.number_of_nodes() > 1 else {}
    bet_cent = nx.betweenness_centrality(simple_u) if simple_u.number_of_nodes() > 2 else {}

    filtered_entity_ids = {
        str(e.id)
        for e in entities
        if not entity_type or e.entity_type == entity_type.upper()
    }

    nodes: List[Dict[str, Any]] = []
    for ent in entities:
        nid = str(ent.id)
        if nid not in filtered_entity_ids:
            continue
        m_cnt, ev_cnt = mention_counts.get(ent.id, (0, 0))
        nodes.append(
            {
                "id": nid,
                "entity_type": ent.entity_type,
                "label": ent.display_label,
                "canonical_value": ent.canonical_value,
                "confidence_score": ent.confidence_score,
                "mention_count": m_cnt,
                "evidence_count": ev_cnt,
                "degree": g.degree(nid),
                "in_degree": g.in_degree(nid),
                "out_degree": g.out_degree(nid),
                "degree_centrality": round(float(deg_cent.get(nid, 0.0)), 4),
                "betweenness_centrality": round(float(bet_cent.get(nid, 0.0)), 4),
            }
        )

    edges: List[Dict[str, Any]] = []
    for rel in relationships:
        if not include_inferred and rel.classification != "OBSERVED":
            continue
        if str(rel.source_entity_id) not in filtered_entity_ids or str(rel.target_entity_id) not in filtered_entity_ids:
            continue
        ev_num, fname = ev_lookup.get(rel.id, ("", ""))
        edges.append(
            {
                "id": str(rel.id),
                "source": str(rel.source_entity_id),
                "target": str(rel.target_entity_id),
                "relationship_type": rel.relationship_type,
                "classification": rel.classification,
                "evidence_id": str(rel.evidence_id),
                "evidence_number": ev_num,
                "original_filename": fname,
                "artifact_id": str(rel.artifact_id) if rel.artifact_id else None,
                "event_timestamp": rel.event_timestamp,
                "confidence_score": rel.confidence_score,
                "supporting_context": rel.supporting_context,
                "properties_json": dict(rel.properties_json or {}),
            }
        )

    sub_u = simple_u.subgraph(filtered_entity_ids)
    connected_components = nx.number_connected_components(sub_u) if sub_u.number_of_nodes() > 0 else 0
    isolated_nodes = sum(1 for _, d in sub_u.degree() if d == 0)

    return {
        "case_id": case_id,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "observed_edge_count": sum(1 for e in edges if e["classification"] == "OBSERVED"),
        "inferred_edge_count": sum(1 for e in edges if e["classification"] == "INFERRED"),
        "connected_components": connected_components,
        "isolated_nodes": isolated_nodes,
        "nodes": nodes,
        "edges": edges,
    }


def find_shortest_entity_path(
    db: Session,
    *,
    case_id: UUID,
    source_entity_id: UUID,
    target_entity_id: UUID,
    directed: bool = False,
    include_inferred: bool = True,
) -> Dict[str, Any]:
    """Traverse the NetworkX graph to find the shortest evidence-backed path between two entities."""
    get_case_or_404(db, case_id)

    src_ent = db.get(Entity, source_entity_id)
    tgt_ent = db.get(Entity, target_entity_id)
    if src_ent is None or src_ent.case_id != case_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source entity '{source_entity_id}' not found in case.",
        )
    if tgt_ent is None or tgt_ent.case_id != case_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target entity '{target_entity_id}' not found in case.",
        )

    entities = list(db.scalars(select(Entity).where(Entity.case_id == case_id)).all())
    entity_map = {str(e.id): e for e in entities}
    relationships = list(
        db.scalars(select(Relationship).where(Relationship.case_id == case_id)).all()
    )

    mg = _build_nx_graph(entities, relationships, include_inferred=include_inferred)
    search_graph = nx.DiGraph(mg) if directed else nx.Graph(mg)

    src_key, tgt_key = str(source_entity_id), str(target_entity_id)
    if not nx.has_path(search_graph, src_key, tgt_key):
        return {
            "case_id": case_id,
            "source_entity_id": source_entity_id,
            "target_entity_id": target_entity_id,
            "path_found": False,
            "hop_count": 0,
            "node_ids": [],
            "nodes": [],
            "hops": [],
        }

    node_path: List[str] = nx.shortest_path(search_graph, src_key, tgt_key)
    rel_by_id = {str(r.id): r for r in relationships}

    hops: List[Dict[str, Any]] = []
    for idx in range(len(node_path) - 1):
        u, v = node_path[idx], node_path[idx + 1]
        edge_candidates: List[Dict[str, Any]] = []
        if mg.has_edge(u, v):
            for k, data in mg.get_edge_data(u, v).items():
                edge_candidates.append(data)
        if not directed and mg.has_edge(v, u):
            for k, data in mg.get_edge_data(v, u).items():
                edge_candidates.append(data)

        # Prefer OBSERVED edges over INFERRED edges when explaining a hop
        edge_candidates.sort(
            key=lambda d: (0 if d.get("classification") == "OBSERVED" else 1, -d.get("confidence_score", 0.0))
        )
        chosen = edge_candidates[0]
        rel_obj = rel_by_id.get(chosen["relationship_id"])

        hops.append(
            {
                "from_entity_id": u,
                "from_label": entity_map[u].display_label,
                "to_entity_id": v,
                "to_label": entity_map[v].display_label,
                "relationship_id": chosen["relationship_id"],
                "relationship_type": chosen["relationship_type"],
                "classification": chosen["classification"],
                "evidence_id": chosen["evidence_id"],
                "artifact_id": chosen.get("artifact_id"),
                "supporting_context": rel_obj.supporting_context if rel_obj else "",
            }
        )

    return {
        "case_id": case_id,
        "source_entity_id": source_entity_id,
        "target_entity_id": target_entity_id,
        "path_found": True,
        "hop_count": len(hops),
        "node_ids": node_path,
        "nodes": [
            {
                "id": nid,
                "entity_type": entity_map[nid].entity_type,
                "label": entity_map[nid].display_label,
            }
            for nid in node_path
        ],
        "hops": hops,
    }

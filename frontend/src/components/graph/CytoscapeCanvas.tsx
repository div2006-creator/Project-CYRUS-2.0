import { useEffect, useRef } from 'react';
import cytoscape, { type Core } from 'cytoscape';
import { Maximize2, RefreshCw, ZoomIn, ZoomOut } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { GraphEdge, GraphNode } from '@/types/forensics';

const NODE_COLORS: Record<string, string> = {
  PERSON: '#1d4ed8',
  PHONE: '#0891b2',
  EMAIL: '#0284c7',
  BANK_ACCOUNT: '#059669',
  TRANSACTION: '#d97706',
  LOCATION: '#475569',
  IDENTIFIER: '#334155',
};

interface CytoscapeCanvasProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  layoutName: 'cose' | 'breadthfirst' | 'circle' | 'grid';
  highlightedNodeIds?: string[];
  highlightedEdgeIds?: string[];
  onSelectNode: (node: GraphNode | null) => void;
  onSelectEdge: (edge: GraphEdge | null) => void;
}

export function CytoscapeCanvas({
  nodes,
  edges,
  layoutName,
  highlightedNodeIds = [],
  highlightedEdgeIds = [],
  onSelectNode,
  onSelectEdge,
}: CytoscapeCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const nodeLookup = new Map(nodes.map((n) => [n.id, n]));
    const edgeLookup = new Map(edges.map((e) => [e.id, e]));

    const elements = [
      ...nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label,
          entity_type: n.entity_type,
          color: NODE_COLORS[n.entity_type] || '#334155',
          degree: n.degree,
        },
      })),
      ...edges.map((e) => ({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.relationship_type,
          classification: e.classification,
        },
      })),
    ];

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            label: 'data(label)',
            color: '#0f172a',
            'font-size': '10px',
            'font-weight': 600,
            'text-valign': 'bottom',
            'text-margin-y': 5,
            'text-background-color': '#ffffff',
            'text-background-opacity': 0.85,
            'text-background-padding': '2px',
            width: 30,
            height: 30,
            'border-width': 2,
            'border-color': '#ffffff',
          },
        },
        {
          selector: 'edge',
          style: {
            width: 2,
            'line-color': '#475569',
            'target-arrow-color': '#475569',
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            label: 'data(label)',
            'font-size': '8px',
            color: '#475569',
            'text-rotation': 'autorotate',
            'text-background-color': '#ffffff',
            'text-background-opacity': 0.9,
            'text-background-padding': '1px',
          },
        },
        {
          selector: 'edge[classification = "OBSERVED"]',
          style: {
            'line-style': 'solid',
            'line-color': '#1d4ed8',
            'target-arrow-color': '#1d4ed8',
          },
        },
        {
          selector: 'edge[classification = "INFERRED"]',
          style: {
            'line-style': 'dashed',
            'line-dash-pattern': [6, 4],
            'line-color': '#d97706',
            'target-arrow-color': '#d97706',
          },
        },
        {
          selector: '.dimmed',
          style: {
            opacity: 0.2,
          },
        },
        {
          selector: '.highlighted',
          style: {
            'border-width': 3,
            'border-color': '#06b6d4',
            opacity: 1,
          },
        },
        {
          selector: 'edge.highlighted',
          style: {
            width: 3.5,
            'line-color': '#0891b2',
            'target-arrow-color': '#0891b2',
            opacity: 1,
          },
        },
        {
          selector: ':selected',
          style: {
            'border-width': 3,
            'border-color': '#0f172a',
          },
        },
      ],
      layout: {
        name: layoutName,
        animate: false,
        padding: 36,
      },
    });

    cy.on('tap', 'node', (evt) => {
      const node = evt.target;
      cy.elements().removeClass('dimmed highlighted');
      const neighborhood = node.closedNeighborhood();
      cy.elements().not(neighborhood).addClass('dimmed');
      neighborhood.addClass('highlighted');
      onSelectEdge(null);
      onSelectNode(nodeLookup.get(node.id()) ?? null);
    });

    cy.on('tap', 'edge', (evt) => {
      const edge = evt.target;
      cy.elements().removeClass('dimmed highlighted');
      edge.addClass('highlighted');
      edge.connectedNodes().addClass('highlighted');
      onSelectNode(null);
      onSelectEdge(edgeLookup.get(edge.id()) ?? null);
    });

    cy.on('tap', (evt) => {
      if (evt.target === cy) {
        cy.elements().removeClass('dimmed highlighted');
        onSelectNode(null);
        onSelectEdge(null);
      }
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [nodes, edges, layoutName, onSelectNode, onSelectEdge]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.elements().removeClass('dimmed highlighted');
    if (highlightedNodeIds.length > 0 || highlightedEdgeIds.length > 0) {
      cy.elements().addClass('dimmed');
      highlightedNodeIds.forEach((id) => {
        cy.getElementById(id).removeClass('dimmed').addClass('highlighted');
      });
      highlightedEdgeIds.forEach((id) => {
        cy.getElementById(id).removeClass('dimmed').addClass('highlighted');
      });
    }
  }, [highlightedNodeIds, highlightedEdgeIds]);

  return (
    <div className="relative h-[540px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-50/40">
      <div ref={containerRef} className="h-full w-full" />
      <div className="absolute right-3 top-3 flex items-center gap-1 rounded-lg border border-slate-200 bg-white/95 p-1 shadow-sm">
        <Button
          size="icon"
          variant="ghost"
          title="Zoom In"
          onClick={() => {
            const cy = cyRef.current;
            if (cy) cy.zoom(cy.zoom() * 1.2);
          }}
        >
          <ZoomIn className="h-4 w-4" />
        </Button>
        <Button
          size="icon"
          variant="ghost"
          title="Zoom Out"
          onClick={() => {
            const cy = cyRef.current;
            if (cy) cy.zoom(cy.zoom() * 0.8);
          }}
        >
          <ZoomOut className="h-4 w-4" />
        </Button>
        <Button
          size="icon"
          variant="ghost"
          title="Fit Graph"
          onClick={() => cyRef.current?.fit(undefined, 32)}
        >
          <Maximize2 className="h-4 w-4" />
        </Button>
        <Button
          size="icon"
          variant="ghost"
          title="Reset Highlight & Layout"
          onClick={() => {
            const cy = cyRef.current;
            if (!cy) return;
            cy.elements().removeClass('dimmed highlighted');
            cy.layout({ name: layoutName, animate: false, padding: 36 }).run();
          }}
        >
          <RefreshCw className="h-4 w-4" />
        </Button>
      </div>

      {/* Legend */}
      <div className="absolute bottom-3 left-3 flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-white/95 px-3 py-1.5 text-[11px] text-slate-700 shadow-sm">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-0.5 w-5 bg-blue-700" />
          OBSERVED (Solid)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-0.5 w-5 border-t-2 border-dashed border-amber-600" />
          INFERRED (Dashed)
        </span>
      </div>
    </div>
  );
}

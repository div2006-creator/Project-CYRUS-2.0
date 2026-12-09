import { api } from './api';
import type { CaseGraph, RelationshipDetail, ShortestPathResult } from '@/types/forensics';

export const graphService = {
  async build(caseId: string, actor = 'investigator'): Promise<CaseGraph> {
    const { data } = await api.post<CaseGraph>(`/cases/${caseId}/graph/build`, null, {
      params: { actor },
    });
    return data;
  },

  async getGraph(
    caseId: string,
    params?: { include_inferred?: boolean; entity_type?: string; refresh?: boolean },
    signal?: AbortSignal
  ): Promise<CaseGraph> {
    const { data } = await api.get<CaseGraph>(`/cases/${caseId}/graph`, {
      params,
      signal,
    });
    return data;
  },

  async listRelationships(
    caseId: string,
    params?: { classification?: string; relationship_type?: string; entity_id?: string },
    signal?: AbortSignal
  ): Promise<RelationshipDetail[]> {
    const { data } = await api.get<RelationshipDetail[]>(`/cases/${caseId}/relationships`, {
      params,
      signal,
    });
    return data;
  },

  async getRelationshipDetail(relationshipId: string, signal?: AbortSignal): Promise<RelationshipDetail> {
    const { data } = await api.get<RelationshipDetail>(`/relationships/${relationshipId}`, {
      signal,
    });
    return data;
  },

  async findShortestPath(
    caseId: string,
    params: {
      source_entity_id: string;
      target_entity_id: string;
      directed?: boolean;
      include_inferred?: boolean;
    },
    signal?: AbortSignal
  ): Promise<ShortestPathResult> {
    const { data } = await api.get<ShortestPathResult>(`/cases/${caseId}/paths`, {
      params,
      signal,
    });
    return data;
  },
};

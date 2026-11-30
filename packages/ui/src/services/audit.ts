// This project was developed with assistance from AI tools.

import { apiGet, apiGetBlob } from '@/lib/api-client';
import { AuditSearchResponseSchema, type AuditSearchResponse } from '@/schemas/audit';

export interface AuditFilters {
    days?: number;
    eventType?: string;
    applicationId?: number;
    workflow?: boolean;
}

export interface AuditSearchParams extends AuditFilters {
    limit?: number;
    offset?: number;
    includeEventTypes?: boolean;
    sortBy?: 'timestamp' | 'event_type' | 'user_id';
    sortDir?: 'asc' | 'desc';
}

function filterParams(filters: AuditFilters) {
    const search = new URLSearchParams();
    if (filters.days != null) search.set('days', String(filters.days));
    if (filters.eventType) search.set('event_type', filters.eventType);
    if (filters.applicationId != null) search.set('application_id', String(filters.applicationId));
    if (filters.workflow != null) search.set('workflow', String(filters.workflow));
    return search;
}

export async function fetchAuditEventsFiltered(params: AuditSearchParams): Promise<AuditSearchResponse> {
    const search = filterParams(params);
    if (params.limit != null) search.set('limit', String(params.limit));
    if (params.offset != null) search.set('offset', String(params.offset));
    if (params.includeEventTypes) search.set('include_event_types', 'true');
    if (params.sortBy) search.set('sort_by', params.sortBy);
    if (params.sortDir) search.set('sort_dir', params.sortDir);
    return AuditSearchResponseSchema.parse(await apiGet<unknown>(`/api/audit/search?${search}`));
}

export async function fetchApplicationAudit(applicationId: number): Promise<AuditSearchResponse> {
    const data = await apiGet<unknown>(`/api/audit/application/${applicationId}`);
    return AuditSearchResponseSchema.parse(data);
}

export function fetchAuditExport(filters: AuditFilters): Promise<Blob> {
    const search = filterParams(filters);
    search.set('fmt', 'csv');
    search.set('limit', '5000');
    return apiGetBlob(`/api/audit/export?${search}`);
}

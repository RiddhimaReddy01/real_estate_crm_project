// This project was developed with assistance from AI tools.

import { useQuery } from '@tanstack/react-query';
import {
    fetchApplicationAudit,
    fetchAuditEventsFiltered,
    type AuditSearchParams,
} from '@/services/audit';

export function useAuditEvents(limit: number) {
    return useAuditEventsFiltered({ limit, workflow: true });
}

export function useAuditEventsFiltered(params: AuditSearchParams) {
    return useQuery({
        queryKey: ['audit', 'events', params],
        queryFn: () => fetchAuditEventsFiltered(params),
    });
}

export function useApplicationAudit(applicationId: number) {
    return useQuery({
        queryKey: ['audit', 'application', applicationId],
        queryFn: () => fetchApplicationAudit(applicationId),
        enabled: Number.isSafeInteger(applicationId) && applicationId > 0,
    });
}

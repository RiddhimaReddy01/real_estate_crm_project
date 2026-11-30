// This project was developed with assistance from AI tools.

import { useQuery } from '@tanstack/react-query';
import { useLocation } from '@tanstack/react-router';
import { STAGE_ORDER } from '@/schemas/enums';
import { fetchApplications, fetchApplication, type ApplicationsQueryParams } from '@/services/applications';

export function useApplications(enabled = true) {
    return useQuery({
        queryKey: ['applications'],
        queryFn: () => fetchApplications(),
        enabled,
    });
}

export function useBorrowerDashboardApplication(enabled = true) {
    const search = useLocation({ select: (location) => location.searchStr });
    const requestedId = Number(new URLSearchParams(search).get('applicationId'));
    const applicationsQuery = useApplications(enabled);
    const applications = applicationsQuery.data?.data ?? [];
    const application = applications.find(({ id }) => id === requestedId)
        ?? [...applications].sort(
            (a, b) => STAGE_ORDER.indexOf(b.stage) - STAGE_ORDER.indexOf(a.stage),
        )[0];
    return { application, applications, applicationsQuery };
}

export function usePipelineApplications(params: ApplicationsQueryParams) {
    return useQuery({
        queryKey: ['applications', 'pipeline', params],
        queryFn: () => fetchApplications(params),
    });
}

export function useApplication(id: number | undefined) {
    return useQuery({
        queryKey: ['applications', id],
        queryFn: () => fetchApplication(id!),
        enabled: id != null,
    });
}

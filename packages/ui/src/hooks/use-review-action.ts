import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiPost } from '@/lib/api-client';

export function useReviewAction(applicationId: number | undefined) {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: ({ action, body }: { action: string; body?: unknown }) => {
            if (applicationId == null) throw new Error('An application is required.');
            return apiPost<unknown>(`/api/applications/${applicationId}/${action}`, body);
        },
        onSuccess: () => queryClient.invalidateQueries({ queryKey: ['applications'] }),
    });
}

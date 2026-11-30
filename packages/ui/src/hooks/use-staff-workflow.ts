import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { fetchBorrowerIntake } from '@/services/borrower-workflow';
import {
    fetchHandoffHistory, fetchReviewSummary, fetchStaff, requestLoanDocument,
    resolveLoanDocumentRequest, sendHandoff,
} from '@/services/staff-workflow';

export function useStaffDirectory(role: 'loan_officer' | 'underwriter', enabled: boolean) {
    return useQuery({ queryKey: ['workflow', 'staff', role], queryFn: () => fetchStaff(role), enabled });
}

export function useHandoffHistory(id: number) {
    return useQuery({ queryKey: ['workflow', id, 'history'], queryFn: () => fetchHandoffHistory(id) });
}

export function useStaffIntake(id: number) {
    return useQuery({ queryKey: ['workflow', id, 'intake'], queryFn: () => fetchBorrowerIntake(id) });
}

export function useReviewSummary(id: number) {
    return useMutation({ mutationFn: () => fetchReviewSummary(id) });
}

export function useSendHandoff(id: number) {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: ({ destination, staffId }: { destination: 'transfer' | 'underwriter'; staffId: string }) =>
            sendHandoff(id, destination, staffId),
        onSuccess: () => {
            void queryClient.invalidateQueries({ queryKey: ['applications'] });
            void queryClient.invalidateQueries({ queryKey: ['workflow', id] });
        },
    });
}

export function useLoanDocumentRequest(id: number) {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: (description: string) => requestLoanDocument(id, description),
        onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ['applications', id] }); },
    });
}

export function useResolveDocumentRequest(id: number) {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: (conditionId: number) => resolveLoanDocumentRequest(id, conditionId),
        onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ['applications', id] }); },
    });
}

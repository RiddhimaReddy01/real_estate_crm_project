import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
    fetchBorrowerIntake,
    fetchLoanOfficers,
    saveBorrowerIntake,
    submitBorrowerApplication,
    type IntakeField,
} from '@/services/borrower-workflow';

export function useBorrowerWorkflow(id: number) {
    const client = useQueryClient();
    const key = ['applications', id, 'intake'];
    const intake = useQuery({ queryKey: key, queryFn: () => fetchBorrowerIntake(id) });
    const officers = useQuery({
        queryKey: ['workflow', 'staff', 'loan_officer'],
        queryFn: fetchLoanOfficers,
        enabled: intake.data?.editable === true,
    });
    const save = useMutation({
        mutationFn: (fields: Partial<Record<IntakeField, string | null>>) => saveBorrowerIntake(id, fields),
        onSuccess: (data) => {
            client.setQueryData(key, data);
            return client.invalidateQueries({ queryKey: ['applications'] });
        },
    });
    const submit = useMutation({
        mutationFn: (officerId: string) => submitBorrowerApplication(id, officerId),
        onSuccess: (data) => {
            client.setQueryData(key, data);
            return client.invalidateQueries({ queryKey: ['applications'] });
        },
    });
    return { intake, officers, save, submit };
}

import { z } from 'zod';
import { apiGet, apiPost } from '@/lib/api-client';

const memberSchema = z.object({ id: z.string(), name: z.string() });
const handoffSchema = z.object({
    id: z.number(),
    timestamp: z.string(),
    from_role: z.string(),
    from_name: z.string().nullable(),
    to_role: z.string(),
    to_name: z.string(),
    action: z.string().nullable(),
});
const summarySchema = z.object({ lines: z.array(z.string()), mind_notes: z.array(z.string()) });
const messageSchema = z.object({ message: z.string() });

const base = '/api/workflow';
const applicationPath = (id: number) => `${base}/applications/${id}`;

export async function fetchStaff(role: 'loan_officer' | 'underwriter') {
    return z.array(memberSchema).parse(await apiGet(`${base}/staff/${role}`));
}

export async function fetchHandoffHistory(id: number) {
    return z.array(handoffSchema).parse(await apiGet(`${applicationPath(id)}/history`));
}

export async function fetchReviewSummary(id: number) {
    return summarySchema.parse(await apiGet(`${applicationPath(id)}/summary`));
}

export async function sendHandoff(id: number, destination: 'transfer' | 'underwriter', staffId: string) {
    return memberSchema.parse(await apiPost(`${applicationPath(id)}/${destination}`, { staff_id: staffId }));
}

export async function requestLoanDocument(id: number, description: string) {
    return messageSchema.parse(await apiPost(`${applicationPath(id)}/document-requests`, { description }));
}

export async function resolveLoanDocumentRequest(id: number, conditionId: number) {
    return messageSchema.parse(await apiPost(`${applicationPath(id)}/document-requests/${conditionId}/resolve`));
}

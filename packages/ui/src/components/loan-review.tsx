import { useState } from 'react';
import { useAuth } from '@/contexts/auth-context';
import {
    useHandoffHistory, useLoanDocumentRequest, useReviewSummary, useSendHandoff,
    useStaffDirectory, useStaffIntake,
} from '@/hooks/use-staff-workflow';
import { formatCurrency } from '@/lib/format';
import type { ApplicationStage } from '@/schemas/enums';

const buttonClass = 'rounded-lg bg-[#1e3a5f] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50';
const inputClass = 'min-h-10 rounded-lg border border-border bg-background px-3 text-sm';

export function HandoffHistory({ applicationId }: { applicationId: number }) {
    const history = useHandoffHistory(applicationId);
    if (!history.data?.length) return null;
    return (
        <section aria-label="Handoff history" className="mt-4">
            <h3 className="mb-2 text-sm font-semibold">Handoff history</h3>
            <ol className="divide-y divide-border text-sm">
                {history.data.map((event) => (
                    <li key={event.id} className="flex flex-wrap justify-between gap-2 py-2">
                        <span>{event.from_name || event.from_role.replace(/_/g, ' ')} → {event.to_name}</span>
                        <time dateTime={event.timestamp} className="text-muted-foreground">
                            {new Date(event.timestamp).toLocaleString()}
                        </time>
                    </li>
                ))}
            </ol>
        </section>
    );
}

export function LoanReview({
    applicationId, stage, onTransferred,
}: {
    applicationId: number;
    stage: ApplicationStage;
    onTransferred: (name: string) => void;
}) {
    const auth = useAuth();
    const intake = useStaffIntake(applicationId);
    const summary = useReviewSummary(applicationId);
    const handoff = useSendHandoff(applicationId);
    const request = useLoanDocumentRequest(applicationId);
    const [target, setTarget] = useState<'transfer' | 'underwriter'>('underwriter');
    const [recipient, setRecipient] = useState('');
    const [description, setDescription] = useState('');
    const canReview = stage === 'application' || stage === 'processing';
    const directory = useStaffDirectory(target === 'transfer' ? 'loan_officer' : 'underwriter', canReview);
    const fields = intake.data?.fields;
    const team = directory.data?.filter((member) => member.id !== auth.user?.user_id) ?? [];

    return (
        <section className="mb-6 space-y-5 rounded-xl border border-border bg-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-base font-semibold">Loan review</h2>
                <button type="button" className={buttonClass} onClick={() => summary.mutate()} disabled={summary.isPending}>
                    {summary.isPending ? 'Summarizing…' : 'Summarize with MIND'}
                </button>
            </div>
            {fields && (
                <dl className="grid gap-3 text-sm sm:grid-cols-3">
                    <div><dt className="text-muted-foreground">Employment</dt><dd>{fields.employment_status?.replace(/_/g, ' ') ?? '—'}</dd></div>
                    <div><dt className="text-muted-foreground">Gross monthly income</dt><dd>{fields.gross_monthly_income != null ? formatCurrency(Number(fields.gross_monthly_income)) : '—'}</dd></div>
                    <div><dt className="text-muted-foreground">Monthly debts</dt><dd>{fields.monthly_debts != null ? formatCurrency(Number(fields.monthly_debts)) : '—'}</dd></div>
                </dl>
            )}
            {summary.error && <p role="alert" className="text-sm text-red-600">{summary.error.message}</p>}
            {summary.data && (
                <div className="rounded-lg bg-muted p-4 text-sm">
                    <h3 className="mb-2 font-semibold">Review summary</h3>
                    <ul className="list-disc space-y-1 pl-5">
                        {summary.data.lines.map((line, index) => <li key={index}>{line}</li>)}
                    </ul>
                    {summary.data.mind_notes.length > 0 ? (
                        <div className="mt-3">
                            <h4 className="font-medium">Handoff notes from MIND</h4>
                            <ul className="mt-1 list-disc space-y-1 pl-5">
                                {summary.data.mind_notes.map((note) => <li key={note}>{note}</li>)}
                            </ul>
                        </div>
                    ) : <p className="mt-3 text-muted-foreground">No matching handoff notes retrieved from MIND.</p>}
                </div>
            )}
            {canReview && (
                <>
                    <form className="space-y-2 border-t border-border pt-4" onSubmit={(event) => {
                        event.preventDefault();
                        request.mutate(description.trim(), { onSuccess: () => setDescription('') });
                    }}>
                        <label className="block text-sm font-medium" htmlFor="document-request">Request a document or correction</label>
                        <div className="flex flex-wrap gap-2">
                            <input id="document-request" value={description} onChange={(event) => setDescription(event.target.value)} maxLength={500} required className={`${inputClass} flex-1`} />
                            <button className={buttonClass} disabled={!description.trim() || request.isPending}>Send request</button>
                        </div>
                        {request.error && <p role="alert" className="text-sm text-red-600">{request.error.message}</p>}
                        {request.data && <p role="status" className="text-sm">{request.data.message}</p>}
                    </form>
                    <form className="space-y-2 border-t border-border pt-4" onSubmit={(event) => {
                        event.preventDefault();
                        handoff.mutate({ destination: target, staffId: recipient }, {
                            onSuccess: (member) => { if (target === 'transfer') onTransferred(member.name); },
                        });
                    }}>
                        <div className="flex flex-wrap items-end gap-2">
                            <label className="flex flex-col gap-1 text-sm font-medium">
                                Handoff
                                <select value={target} className={inputClass} onChange={(event) => {
                                    setTarget(event.target.value === 'transfer' ? 'transfer' : 'underwriter');
                                    setRecipient('');
                                    handoff.reset();
                                }} disabled={handoff.isPending}>
                                    <option value="underwriter">Send to underwriting</option>
                                    <option value="transfer">Transfer to another loan officer</option>
                                </select>
                            </label>
                            <label className="flex flex-col gap-1 text-sm font-medium">
                                {target === 'transfer' ? 'Receiving loan officer' : 'Assigned underwriter'}
                                <select value={recipient} required className={inputClass} onChange={(event) => setRecipient(event.target.value)} disabled={handoff.isPending}>
                                    <option value="">{directory.isLoading ? 'Loading staff…' : 'Select a person'}</option>
                                    {team.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}
                                </select>
                            </label>
                            <button className={buttonClass} disabled={!recipient || handoff.isPending}>
                                {target === 'transfer' ? 'Transfer loan' : 'Send to underwriting'}
                            </button>
                        </div>
                        {directory.error && <p role="alert" className="text-sm text-red-600">{directory.error.message}</p>}
                        {handoff.error && <p role="alert" className="text-sm text-red-600">{handoff.error.message}</p>}
                    </form>
                </>
            )}
            {handoff.data && <p role="status" className="text-sm font-semibold">Assigned to {handoff.data.name}.</p>}
            <HandoffHistory applicationId={applicationId} />
        </section>
    );
}

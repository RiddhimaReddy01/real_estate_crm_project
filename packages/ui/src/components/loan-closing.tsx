import { useState } from 'react';
import { HandoffHistory } from '@/components/loan-review';
import { useReviewAction } from '@/hooks/use-review-action';
import { formatCurrency } from '@/lib/format';
import type { ApplicationResponse } from '@/schemas/applications';
import type { Condition } from '@/schemas/conditions';
import type { DisclosureStatusResponse } from '@/schemas/disclosures';
import { LOAN_TYPE_LABELS, type ApplicationStage } from '@/schemas/enums';

const actionStyle = 'rounded-md bg-[#1e3a5f] px-4 py-2 text-sm font-medium text-white hover:bg-[#152e42] disabled:opacity-50';

export function BorrowerClosingCard({ application, conditions, disclosures }: {
    application: ApplicationResponse;
    conditions: Condition[] | undefined;
    disclosures: DisclosureStatusResponse | undefined;
}) {
    const sign = useReviewAction(application.id);
    const [accepted, setAccepted] = useState(false);
    const { stage } = application;
    if (!['conditional_approval', 'clear_to_close', 'signed', 'closed'].includes(stage)) return null;

    const outstanding = conditions?.filter(({ status }) => status !== 'cleared' && status !== 'waived');
    const canSign = stage === 'clear_to_close' && outstanding?.length === 0 && disclosures?.all_acknowledged;

    return (
        <section className="rounded-xl border border-border bg-card p-5">
            <h2 className="font-semibold">Closing</h2>
            {stage === 'conditional_approval' && (
                <p className="mt-2 text-sm text-muted-foreground">
                    Your loan is conditionally approved. Respond to the requests below so your underwriter can review them.
                </p>
            )}
            {stage === 'clear_to_close' && (
                <div className="mt-2 space-y-3 text-sm">
                    <p>{canSign ? 'Your loan is ready to accept and sign.' : 'Review the remaining disclosures and check the conditions below.'}</p>
                    {canSign && (
                        <>
                            <dl className="grid gap-2 rounded-md border border-border p-3 sm:grid-cols-3">
                                <div><dt className="text-muted-foreground">Loan amount</dt><dd>{application.loan_amount == null ? '—' : formatCurrency(application.loan_amount)}</dd></div>
                                <div><dt className="text-muted-foreground">Loan type</dt><dd>{application.loan_type ? LOAN_TYPE_LABELS[application.loan_type] : '—'}</dd></div>
                                <div><dt className="text-muted-foreground">Property</dt><dd>{application.property_address || '—'}</dd></div>
                            </dl>
                            <label className="flex items-start gap-2">
                                <input type="checkbox" checked={accepted} onChange={(event) => setAccepted(event.target.checked)} />
                                <span>I accept these demo terms and agree to record a simulated signature.</span>
                            </label>
                            <button type="button" disabled={!accepted || sign.isPending} className={actionStyle}
                                onClick={() => sign.mutate({ action: 'closing/sign', body: { accepted: true } })}>
                                {sign.isPending ? 'Signing…' : 'Accept and Sign'}
                            </button>
                        </>
                    )}
                </div>
            )}
            {stage === 'signed' && <p className="mt-2 text-sm">Signed. Your loan officer will close your loan.</p>}
            {stage === 'closed' && <p className="mt-2 text-sm">Your loan is closed.</p>}
            {sign.isError && <p role="alert" className="mt-2 text-sm text-red-600">{sign.error.message}</p>}
            <HandoffHistory applicationId={application.id} />
        </section>
    );
}

export function StaffClosingCard({ applicationId, stage }: { applicationId: number; stage: ApplicationStage }) {
    const close = useReviewAction(applicationId);
    if (stage !== 'signed' && stage !== 'closed') return null;

    return (
        <section className="rounded-xl border border-border bg-card p-5">
            <h2 className="font-semibold">Closing</h2>
            {stage === 'closed' ? <p className="mt-2 text-sm">Loan closed.</p> : (
                <div className="mt-2 space-y-3">
                    <p className="text-sm">The borrower signed the demo terms. Close the loan to finish this application.</p>
                    <button type="button" className={actionStyle} disabled={close.isPending}
                        onClick={() => close.mutate({ action: 'closing/close' })}>
                        {close.isPending ? 'Closing…' : 'Close loan'}
                    </button>
                </div>
            )}
            {close.isError && <p role="alert" className="mt-2 text-sm text-red-600">{close.error.message}</p>}
        </section>
    );
}

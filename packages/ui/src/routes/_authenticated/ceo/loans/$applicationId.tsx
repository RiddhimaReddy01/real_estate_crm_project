// This project was developed with assistance from AI tools.

import { createFileRoute, Link } from '@tanstack/react-router';
import { executiveStageLabel, formatLabel } from '@/components/executive-loans';
import { useApplication } from '@/hooks/use-applications';
import { useApplicationAudit } from '@/hooks/use-audit';
import { useConditions } from '@/hooks/use-conditions';
import { useDecisions } from '@/hooks/use-decisions';
import { ApiError } from '@/lib/api-client';
import { auditActorName, eventDescription, formatAuditTimestamp, isWorkflowEvent } from '@/lib/audit-events';
import { staffName } from '@/lib/staff-names';
import { LOAN_TYPE_LABELS } from '@/schemas/enums';

export const Route = createFileRoute('/_authenticated/ceo/loans/$applicationId')({
    component: ExecutiveLoanDetail,
});

const money = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
});

const sectionClass = 'rounded-xl border border-border bg-white p-5 dark:bg-slate-900';
const linkClass = 'text-sm font-medium text-[#1e3a5f] underline-offset-2 hover:underline dark:text-sky-400';

function LoadFailure({ label, retry }: { label: string; retry: () => void }) {
    return <p role="alert" className="text-sm">Could not load {label}. <button type="button" onClick={retry} className="underline">Try again</button></p>;
}

function ExecutiveLoanDetail() {
    const params = Route.useParams();
    const numericId = Number(params.applicationId);
    const id = /^\d+$/.test(params.applicationId) && numericId > 0 && numericId <= 2_147_483_647 ? numericId : undefined;
    const application = useApplication(id);
    const app = application.data;
    const timeline = useApplicationAudit(app?.id ?? 0);
    const conditions = useConditions(app?.id);
    const decisions = useDecisions(app?.id);
    const milestones = timeline.data?.events.filter(isWorkflowEvent) ?? [];
    const outstanding = conditions.data?.data.filter((condition) => condition.status !== 'cleared' && condition.status !== 'waived') ?? [];
    const borrower = app?.borrowers.find((item) => item.is_primary) ?? app?.borrowers[0];
    const notFound = application.error instanceof ApiError && application.error.status === 404;

    return (
        <div className="mx-auto max-w-[1280px] space-y-5 p-6 md:p-8">
            <nav aria-label="Breadcrumb" className="flex items-center gap-3">
                <Link to="/ceo" className={linkClass}>Executive Dashboard</Link>
                <span aria-hidden="true">/</span>
                <Link to="/ceo/loans" className={linkClass}>Loans</Link>
            </nav>
            {id == null || notFound ? <h1 className="text-2xl font-bold">Application not found</h1> : (
                <>
                    <header>
                        <h1 className="text-2xl font-bold">Loan #{id}</h1>
                        {borrower && <p className="mt-1 text-sm text-muted-foreground">{borrower.first_name} {borrower.last_name}</p>}
                    </header>
                    {application.isPending && <p role="status" className="text-sm">Loading application…</p>}
                    {application.isError && <LoadFailure label="application" retry={() => void application.refetch()} />}
                    {app && (
                        <>
                            <section aria-label="Loan summary" className={sectionClass}>
                                <dl className="grid gap-4 text-sm sm:grid-cols-2 xl:grid-cols-4">
                                    <div><dt className="text-muted-foreground">Current stage</dt><dd className="font-semibold">{executiveStageLabel(app.stage)}</dd></div>
                                    <div><dt className="text-muted-foreground">Loan officer</dt><dd>{app.assigned_to ? staffName(app.assigned_to) : 'Unassigned'}</dd></div>
                                    <div><dt className="text-muted-foreground">Underwriter</dt><dd>{app.oversight?.assigned_underwriter ? staffName(app.oversight.assigned_underwriter) : 'Unassigned'}</dd></div>
                                    <div><dt className="text-muted-foreground">Loan amount</dt><dd>{app.loan_amount != null ? money.format(app.loan_amount) : '—'}</dd></div>
                                    <div><dt className="text-muted-foreground">Loan type</dt><dd>{app.loan_type ? LOAN_TYPE_LABELS[app.loan_type] : '—'}</dd></div>
                                    <div><dt className="text-muted-foreground">Property</dt><dd>{app.property_address ?? '—'}</dd></div>
                                    <div><dt className="text-muted-foreground">Created</dt><dd><time dateTime={app.created_at}>{formatAuditTimestamp(app.created_at)}</time></dd></div>
                                    <div><dt className="text-muted-foreground">Days in stage</dt><dd>{app.oversight?.days_in_stage ?? '—'}</dd></div>
                                </dl>
                            </section>

                            <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
                                <section className={sectionClass} aria-labelledby="loan-timeline-heading">
                                    <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
                                        <h2 id="loan-timeline-heading" className="text-lg font-semibold">Processing Timeline</h2>
                                        <Link to="/ceo/audit" search={{ applicationId: app.id }} className={linkClass}>Full Audit Trail</Link>
                                    </div>
                                    {timeline.isPending && <p role="status" className="text-sm">Loading milestones…</p>}
                                    {timeline.isError && <LoadFailure label="milestones" retry={() => void timeline.refetch()} />}
                                    {timeline.isSuccess && milestones.length === 0 && <p className="text-sm text-muted-foreground">No processing milestones recorded.</p>}
                                    {milestones.length > 0 && (
                                        <ol className="ml-2 space-y-5 border-l border-border pl-5">
                                            {milestones.map((event) => (
                                                <li key={event.id} className="relative text-sm before:absolute before:-left-[25px] before:top-1.5 before:h-2 before:w-2 before:rounded-full before:bg-[#1e3a5f] dark:before:bg-sky-400">
                                                    <time dateTime={event.timestamp} className="block text-xs text-muted-foreground">{formatAuditTimestamp(event.timestamp)}</time>
                                                    <p className="font-semibold">
                                                        {formatLabel(event.event_type)}
                                                        {event.event_data?.synthetic === true && <span className="ml-2 text-xs text-muted-foreground">Demo event</span>}
                                                    </p>
                                                    {eventDescription(event) !== formatLabel(event.event_type) && <p>{eventDescription(event)}</p>}
                                                    <p className="text-xs text-muted-foreground">
                                                        {auditActorName(event)}{event.user_role ? ` (${formatLabel(event.user_role)})` : ''}
                                                    </p>
                                                </li>
                                            ))}
                                        </ol>
                                    )}
                                </section>

                                <div className="space-y-5">
                                    <section className={sectionClass} aria-labelledby="loan-conditions-heading">
                                        <h2 id="loan-conditions-heading" className="mb-3 text-lg font-semibold">Outstanding Conditions</h2>
                                        {conditions.isPending && <p role="status" className="text-sm">Loading conditions…</p>}
                                        {conditions.isError && <LoadFailure label="conditions" retry={() => void conditions.refetch()} />}
                                        {conditions.isSuccess && outstanding.length === 0 && <p className="text-sm text-muted-foreground">No outstanding conditions.</p>}
                                        {outstanding.length > 0 && <ul className="space-y-3 text-sm">
                                            {outstanding.map((condition) => (
                                                <li key={condition.id} className="border-l-2 border-border pl-3">
                                                    <p className="font-medium">{condition.description}</p>
                                                    {condition.status && <p className="text-muted-foreground">{formatLabel(condition.status)}</p>}
                                                    {condition.due_date && <p className="text-muted-foreground">Due <time dateTime={condition.due_date}>{formatAuditTimestamp(condition.due_date)}</time></p>}
                                                </li>
                                            ))}
                                        </ul>}
                                    </section>

                                    <section className={sectionClass} aria-labelledby="loan-decisions-heading">
                                        <h2 id="loan-decisions-heading" className="mb-3 text-lg font-semibold">Decisions</h2>
                                        {decisions.isPending && <p role="status" className="text-sm">Loading decisions…</p>}
                                        {decisions.isError && <LoadFailure label="decisions" retry={() => void decisions.refetch()} />}
                                        {decisions.data?.data.length === 0 && <p className="text-sm text-muted-foreground">No decisions recorded.</p>}
                                        {!!decisions.data?.data.length && <ul className="space-y-3 text-sm">
                                            {decisions.data.data.map((decision) => (
                                                <li key={decision.id} className="border-l-2 border-border pl-3">
                                                    <p className="font-medium">{formatLabel(decision.decision_type)}</p>
                                                    {decision.created_at && <time dateTime={decision.created_at} className="block text-xs text-muted-foreground">{formatAuditTimestamp(decision.created_at)}</time>}
                                                    {decision.decided_by && <p className="text-muted-foreground">{staffName(decision.decided_by)}</p>}
                                                    {decision.rationale && <p>{decision.rationale}</p>}
                                                    {!!decision.denial_reasons?.length && <ul className="list-disc pl-5">{decision.denial_reasons.map((reason, index) => <li key={`${index}-${reason}`}>{reason}</li>)}</ul>}
                                                </li>
                                            ))}
                                        </ul>}
                                    </section>
                                </div>
                            </div>
                        </>
                    )}
                </>
            )}
        </div>
    );
}


// This project was developed with assistance from AI tools.

import { Link } from '@tanstack/react-router';
import type { ApplicationResponse } from '@/schemas/applications';
import { usePipelineApplications } from '@/hooks/use-applications';
import { formatAuditTimestamp } from '@/lib/audit-events';
import { executiveStageLabel, formatLabel, loanOwner } from './executive-loans-utils';

export function ExecutiveLoanTable({
    applications,
    sort,
}: {
    applications: ApplicationResponse[];
    sort: 'created' | 'updated';
}) {
    return (
        <div className="overflow-x-auto">
            <table aria-label={sort === 'created' ? 'Newest applications' : 'Recently updated loans'} className="w-full text-left text-sm">
                <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
                    <tr>
                        <th scope="col" className="px-4 py-3">Loan</th>
                        <th scope="col" className="px-4 py-3">Stage</th>
                        <th scope="col" className="px-4 py-3">Owner</th>
                        <th scope="col" className="px-4 py-3">{sort === 'created' ? 'Created' : 'Last updated'}</th>
                        <th scope="col" className="px-4 py-3">Last recorded milestone</th>
                        <th scope="col" className="px-4 py-3">Days in stage</th>
                        <th scope="col" className="px-4 py-3">Open conditions</th>
                    </tr>
                </thead>
                <tbody className="divide-y divide-border">
                    {applications.map((application) => {
                        const borrower = application.borrowers.find((item) => item.is_primary) ?? application.borrowers[0];
                        const oversight = application.oversight;
                        const date = sort === 'created' ? application.created_at : application.updated_at;
                        return (
                            <tr key={application.id}>
                                <td className="px-4 py-3">
                                    <Link to="/ceo/loans/$applicationId" params={{ applicationId: String(application.id) }} className="font-semibold text-[#1e3a5f] underline-offset-2 hover:underline dark:text-sky-400">
                                        Loan #{application.id}
                                    </Link>
                                    {borrower && <div className="text-xs text-muted-foreground">{borrower.first_name} {borrower.last_name}</div>}
                                </td>
                                <td className="px-4 py-3">{executiveStageLabel(application.stage)}</td>
                                <td className="px-4 py-3">{loanOwner(application)}</td>
                                <td className="px-4 py-3"><time dateTime={date}>{formatAuditTimestamp(date)}</time></td>
                                <td className="px-4 py-3">
                                    {oversight?.last_milestone ? formatLabel(oversight.last_milestone) : '—'}
                                    {oversight?.last_milestone_at && (
                                        <time dateTime={oversight.last_milestone_at} className="block text-xs text-muted-foreground">
                                            {formatAuditTimestamp(oversight.last_milestone_at)}
                                        </time>
                                    )}
                                </td>
                                <td className="px-4 py-3 tabular-nums">{oversight?.days_in_stage ?? '—'}</td>
                                <td className="px-4 py-3 tabular-nums">
                                    {oversight?.open_conditions ?? '—'}
                                    {!!oversight?.overdue_conditions && (
                                        <div className="text-xs font-medium text-red-700 dark:text-red-300">{oversight.overdue_conditions} overdue</div>
                                    )}
                                </td>
                            </tr>
                        );
                    })}
                </tbody>
            </table>
        </div>
    );
}

export function RecentExecutiveLoans() {
    const query = usePipelineApplications({ sort_by: 'updated_at', limit: 5 });

    return (
        <section aria-labelledby="recent-loans-heading" className="mb-6 rounded-xl border border-border bg-white dark:bg-slate-900">
            <div className="flex flex-wrap items-baseline justify-between gap-2 p-4 sm:p-6">
                <h2 id="recent-loans-heading" className="text-lg font-semibold">Recently Updated Loans</h2>
                <nav aria-label="Loan views" className="flex flex-wrap gap-x-4 gap-y-2 text-sm text-[#1e3a5f] dark:text-sky-400">
                    <Link to="/ceo/loans" search={{ sort: 'created' }} className="hover:underline">Newest applications</Link>
                    <Link to="/ceo/loans" search={{ filter: 'stalled' }} className="hover:underline">Stalled loans</Link>
                    <Link to="/ceo/loans" search={{ filter: 'overdue' }} className="hover:underline">Overdue conditions</Link>
                    <Link to="/ceo/loans" className="font-semibold hover:underline">All loans</Link>
                </nav>
            </div>
            {query.isPending && <p role="status" className="px-6 pb-6 text-sm text-muted-foreground">Loading loans…</p>}
            {query.isError && (
                <p role="alert" className="px-6 pb-6 text-sm">
                    Could not load recent loans. <button type="button" onClick={() => void query.refetch()} className="underline">Try again</button>
                </p>
            )}
            {query.data?.data.length === 0 && <p className="px-6 pb-6 text-sm text-muted-foreground">No applications found.</p>}
            {!!query.data?.data.length && <ExecutiveLoanTable applications={query.data.data} sort="updated" />}
        </section>
    );
}


// This project was developed with assistance from AI tools.

import { useState, type FormEvent } from 'react';
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router';
import { ExecutiveLoanTable } from '@/components/executive-loans';
import { executiveStageLabel } from '@/components/executive-loans-utils';
import { usePipelineApplications } from '@/hooks/use-applications';
import { ApplicationStageSchema, type ApplicationStage } from '@/schemas/enums';

type LoanSort = 'created' | 'updated';
type LoanFilter = 'stalled' | 'overdue';
type LoanSearch = { stage?: ApplicationStage; sort?: 'created'; filter?: LoanFilter; page?: number };

const pageSize = 20;

export const Route = createFileRoute('/_authenticated/ceo/loans/')({
    validateSearch: (search: Record<string, unknown>): LoanSearch => {
        const stage = ApplicationStageSchema.safeParse(search.stage);
        return {
            stage: stage.success ? stage.data : undefined,
            sort: search.sort === 'created' ? 'created' as const : undefined,
            filter: search.filter === 'overdue' || search.filter === 'stalled' ? search.filter as LoanFilter : undefined,
            page: typeof search.page === 'number' && Number.isSafeInteger(search.page) && search.page > 1
                && search.page <= Math.floor(2_147_483_647 / pageSize) ? search.page : undefined,
        };
    },
    component: ExecutiveLoansPage,
});

const filterClass = 'rounded-md border border-border bg-background px-3 py-2 text-sm';

function ExecutiveLoansPage() {
    const search = Route.useSearch();
    const sort: LoanSort = search.sort ?? 'updated';
    const page = search.page ?? 1;
    const [loanId, setLoanId] = useState('');
    const navigate = useNavigate();
    const navigateSearch = Route.useNavigate();
    const loans = usePipelineApplications({
        sort_by: sort === 'created' ? 'created_at' : 'updated_at',
        filter_stage: search.stage,
        filter_stalled: search.filter === 'stalled',
        filter_overdue: search.filter === 'overdue',
        offset: (page - 1) * pageSize,
        limit: pageSize,
    });

    function openLoan(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        const id = Number(loanId);
        if (!Number.isInteger(id) || id < 1 || id > 2_147_483_647) return;
        void navigate({ to: '/ceo/loans/$applicationId', params: { applicationId: String(id) } });
    }

    return (
        <div className="mx-auto max-w-[1280px] p-6 md:p-8">
            <Link to="/ceo" className="text-sm text-[#1e3a5f] hover:underline dark:text-sky-400">Executive Dashboard</Link>
            <div className="mb-5 mt-2 flex flex-wrap items-end justify-between gap-4">
                <h1 className="text-2xl font-bold">Loans</h1>
                <form className="flex flex-wrap items-center gap-2" onSubmit={openLoan}>
                    <label htmlFor="executive-loan-id" className="text-sm">Application ID</label>
                    <input id="executive-loan-id" type="number" required min={1} max={2147483647} step={1} value={loanId} onChange={(event) => setLoanId(event.currentTarget.value)} className={`${filterClass} w-32`} />
                    <button type="submit" className="rounded-md bg-[#1e3a5f] px-3 py-2 text-sm font-medium text-white">Open loan</button>
                </form>
            </div>
            <div className="rounded-xl border border-border bg-white dark:bg-slate-900">
                <div className="flex flex-wrap gap-3 border-b border-border p-4">
                    <label className="flex items-center gap-2 text-sm">
                        Stage
                        <select className={filterClass} value={search.stage ?? ''} onChange={(event) => {
                            const stage = ApplicationStageSchema.safeParse(event.currentTarget.value);
                            void navigateSearch({ search: { ...search, page: undefined, stage: stage.success ? stage.data : undefined } });
                        }}>
                            <option value="">All stages</option>
                            {ApplicationStageSchema.options.map((stage) => <option key={stage} value={stage}>{executiveStageLabel(stage)}</option>)}
                        </select>
                    </label>
                    <label className="flex items-center gap-2 text-sm">
                        Exceptions
                        <select className={filterClass} value={search.filter ?? ''} onChange={(event) => {
                            const filter = event.currentTarget.value;
                            void navigateSearch({ search: { ...search, page: undefined, filter: filter === 'overdue' || filter === 'stalled' ? filter : undefined } });
                        }}>
                            <option value="">All applications</option>
                            <option value="stalled">Stalled loans</option>
                            <option value="overdue">Overdue conditions</option>
                        </select>
                    </label>
                    <label className="flex items-center gap-2 text-sm">
                        Sort
                        <select className={filterClass} value={sort} onChange={(event) => {
                            void navigateSearch({ search: { ...search, page: undefined, sort: event.currentTarget.value === 'created' ? 'created' : undefined } });
                        }}>
                            <option value="updated">Recently updated loans</option>
                            <option value="created">Newest applications</option>
                        </select>
                    </label>
                </div>
                {search.filter === 'stalled' && <p className="px-4 pt-4 text-sm text-muted-foreground">Active loans whose application record has gone more than 7 days without an update.</p>}
                {search.filter === 'overdue' && <p className="px-4 pt-4 text-sm text-muted-foreground">Active loans with an unresolved condition past its due date.</p>}
                {loans.isPending && <p role="status" className="p-4 text-sm text-muted-foreground">Loading loans…</p>}
                {loans.isError && <p role="alert" className="p-4 text-sm">Could not load loans. <button type="button" onClick={() => void loans.refetch()} className="underline">Try again</button></p>}
                {loans.data?.data.length === 0 && <p className="p-4 text-sm text-muted-foreground">No applications found for these filters.</p>}
                {!!loans.data?.data.length && <ExecutiveLoanTable applications={loans.data.data} sort={sort} />}
                {loans.data && (page > 1 || loans.data.pagination.has_more) && (
                    <nav aria-label="Loan pages" className="flex items-center justify-between gap-4 border-t border-border p-4 text-sm">
                        <button type="button" disabled={page < 2} onClick={() => void navigateSearch({ search: { ...search, page: page - 1 } })} className="hover:underline disabled:opacity-50">Previous</button>
                        <span>Page {page} of {Math.max(1, Math.ceil(loans.data.pagination.total / pageSize))}</span>
                        <button type="button" disabled={!loans.data.pagination.has_more} onClick={() => void navigateSearch({ search: { ...search, page: page + 1 } })} className="hover:underline disabled:opacity-50">Next</button>
                    </nav>
                )}
            </div>
        </div>
    );
}


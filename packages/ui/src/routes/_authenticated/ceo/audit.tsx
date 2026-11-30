// This project was developed with assistance from AI tools.

import { useState } from 'react';
import { createFileRoute, Link } from '@tanstack/react-router';
import {
    Shield,
    ChevronLeft,
    ChevronRight,
    Download,
    ArrowUpDown,
} from 'lucide-react';
import { useAuditEventsFiltered } from '@/hooks/use-audit';
import { auditActorName, auditEventLabel, eventDescription, formatAuditTimestamp } from '@/lib/audit-events';
import { fetchAuditExport, type AuditFilters } from '@/services/audit';
import { cn } from '@/lib/utils';

export const Route = createFileRoute('/_authenticated/ceo/audit')({
    validateSearch: (search: Record<string, unknown>): { applicationId?: number } => {
        const id = Number(search.applicationId);
        return Number.isSafeInteger(id) && id > 0 ? { applicationId: id } : {};
    },
    component: AuditTrailPage,
});

// -- Constants ----------------------------------------------------------------

const TIME_RANGES = [
    { label: '30 days', value: 30 },
    { label: '60 days', value: 60 },
    { label: '90 days', value: 90 },
    { label: '180 days', value: 180 },
    { label: '1 year', value: 365 },
    { label: 'All time', value: undefined },
] as const;

const PAGE_SIZE = 50;

const EVENT_TYPE_BADGE: Record<string, string> = {
    application_created: 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400',
    application_updated: 'bg-sky-100 text-sky-700 dark:bg-sky-900/30 dark:text-sky-400',
    application_submitted: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900/30 dark:text-indigo-400',
    status_changed: 'bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-400',
    stage_transition: 'bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-400',
    document_uploaded: 'bg-teal-100 text-teal-700 dark:bg-teal-900/30 dark:text-teal-400',
    document_extracted: 'bg-cyan-100 text-cyan-700 dark:bg-cyan-900/30 dark:text-cyan-400',
    credit_pulled: 'bg-fuchsia-100 text-fuchsia-700 dark:bg-fuchsia-900/30 dark:text-fuchsia-400',
    prequalification_issued: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400',
    risk_assessment_completed: 'bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-400',
    compliance_check_completed: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400',
    decision: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400',
    decision_created: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400',
    decision_made: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400',
    condition_added: 'bg-rose-100 text-rose-700 dark:bg-rose-900/30 dark:text-rose-400',
    condition_cleared: 'bg-lime-100 text-lime-700 dark:bg-lime-900/30 dark:text-lime-400',
    disclosure_acknowledged: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
    communication_sent: 'bg-sky-100 text-sky-700 dark:bg-sky-900/30 dark:text-sky-400',
    chat_session_started: 'bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-400',
    agent_tool_called: 'bg-pink-100 text-pink-700 dark:bg-pink-900/30 dark:text-pink-400',
    risk_assessment: 'bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-400',
    compliance_check: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400',
};

const ROLE_BADGE: Record<string, string> = {
    borrower: 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400',
    loan_officer: 'bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-400',
    underwriter: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400',
    ceo: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400',
    system: 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-400',
};

type SortField = 'timestamp' | 'event_type';
type SortDir = 'asc' | 'desc';

// -- Helpers ------------------------------------------------------------------

function Skeleton({ className }: { className?: string }) {
    return <div className={cn('animate-pulse rounded-md bg-slate-200 dark:bg-slate-700', className)} />;
}

// -- Component ----------------------------------------------------------------

function AuditTrailPage() {
    const { applicationId } = Route.useSearch();
    return <AuditTrail key={applicationId ?? 'all'} applicationId={applicationId} />;
}

function AuditTrail({ applicationId }: { applicationId?: number }) {
    const [days, setDays] = useState<number | undefined>(applicationId == null ? 90 : undefined);
    const [eventType, setEventType] = useState('');
    const [activity, setActivity] = useState('all');
    const [page, setPage] = useState(0);
    const [sortField, setSortField] = useState<SortField>('timestamp');
    const [sortDir, setSortDir] = useState<SortDir>('desc');
    const [isExporting, setIsExporting] = useState(false);
    const [exportError, setExportError] = useState(false);

    const filters: AuditFilters = {
        days,
        eventType,
        applicationId,
        workflow: activity === 'all' ? undefined : activity === 'workflow',
    };
    const { data, isLoading, isError, refetch } = useAuditEventsFiltered({
        ...filters, includeEventTypes: true, limit: PAGE_SIZE, offset: page * PAGE_SIZE, sortBy: sortField, sortDir,
    });
    const pagedEvents = data?.events ?? [];
    const eventTypes = [...new Set([...(data?.event_types ?? []), eventType])].filter(Boolean).sort();

    function toggleSort(field: SortField) {
        setPage(0);
        if (sortField === field) {
            setSortDir((direction) => (direction === 'asc' ? 'desc' : 'asc'));
        } else {
            setSortField(field);
            setSortDir(field === 'timestamp' ? 'desc' : 'asc');
        }
    }

    async function handleExport() {
        setIsExporting(true);
        setExportError(false);
        try {
            const csv = await fetchAuditExport(filters);
            const url = URL.createObjectURL(csv);
            const link = document.createElement('a');
            link.href = url;
            link.download = 'audit_export.csv';
            link.click();
            window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch {
            setExportError(true);
        } finally {
            setIsExporting(false);
        }
    }

    function SortHeader({ field, children }: { field: SortField; children: React.ReactNode }) {
        const isActive = sortField === field;
        return (
            <button
                onClick={() => toggleSort(field)}
                className="inline-flex items-center gap-1 font-semibold text-muted-foreground hover:text-foreground"
            >
                {children}
                <ArrowUpDown className={cn('h-3 w-3', isActive && 'text-foreground')} />
            </button>
        );
    }

    return (
        <div className="mx-auto max-w-[1280px] p-6 md:p-8">
            {/* Breadcrumb */}
            <nav className="mb-4 text-sm text-muted-foreground">
                <Link to="/ceo" className="hover:text-foreground">Dashboard</Link>
                <span className="mx-2">/</span>
                <span className="text-foreground">Audit Trail</span>
            </nav>

            {/* Header */}
            <div className="mb-6 flex items-center justify-between">
                <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#1e3a5f]/10">
                        <Shield className="h-5 w-5 text-[#1e3a5f]" />
                    </div>
                    <div>
                        <h1 className="text-2xl font-bold text-foreground">Audit Trail</h1>
                        <p className="text-sm text-muted-foreground">
                            {applicationId == null ? 'Portfolio activity' : `Application #${applicationId}`}
                        </p>
                    </div>
                </div>
                <button
                    onClick={handleExport}
                    disabled={isExporting}
                    className="inline-flex items-center gap-2 rounded-lg border border-border bg-white px-4 py-2 text-sm font-medium text-foreground shadow-sm hover:bg-slate-50 dark:bg-slate-900 dark:hover:bg-slate-800"
                >
                    <Download className="h-4 w-4" />
                    {isExporting ? 'Exporting...' : 'Export CSV'}
                </button>
            </div>

            {exportError && <p role="alert" className="mb-4 text-sm text-destructive">Could not export audit events.</p>}

            {/* Filters */}
            <div className="mb-6 flex flex-wrap items-center gap-4">
                <div className="inline-flex rounded-lg border border-border bg-white p-1 dark:bg-slate-900">
                    {TIME_RANGES.map((range) => (
                        <button
                            key={range.label}
                            onClick={() => { setDays(range.value); setPage(0); }}
                            className={cn(
                                'rounded-md px-3 py-1.5 text-sm font-medium transition-colors',
                                days === range.value
                                    ? 'bg-[#1e3a5f] text-white'
                                    : 'text-muted-foreground hover:text-foreground',
                            )}
                        >
                            {range.label}
                        </button>
                    ))}
                </div>

                <select
                    aria-label="Activity category"
                    value={activity}
                    onChange={(e) => { setActivity(e.target.value); setEventType(''); setPage(0); }}
                    className="rounded-lg border border-border bg-white px-3 py-2 text-sm text-foreground shadow-sm dark:bg-slate-900"
                >
                    <option value="all">All activity</option>
                    <option value="workflow">Loan milestones</option>
                    <option value="other">Other audit activity</option>
                </select>
                <select
                    aria-label="Event type"
                    value={eventType}
                    onChange={(e) => { setEventType(e.target.value); setPage(0); }}
                    className="rounded-lg border border-border bg-white px-3 py-2 text-sm text-foreground shadow-sm dark:bg-slate-900"
                >
                    <option value="">All event types</option>
                    {eventTypes.map((type) => (
                        <option key={type} value={type}>
                            {auditEventLabel(type)}
                        </option>
                    ))}
                </select>
            </div>

            {/* Table */}
            <div className="overflow-hidden rounded-xl border border-border bg-white shadow-sm dark:bg-slate-900">
                <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                        <thead>
                            <tr className="border-b border-border bg-slate-50 dark:bg-slate-800/50">
                                <th className="px-6 py-3 text-left">
                                    <SortHeader field="timestamp">Timestamp</SortHeader>
                                </th>
                                <th className="px-6 py-3 text-left">
                                    <SortHeader field="event_type">Event Type</SortHeader>
                                </th>
                                <th className="px-6 py-3 text-left font-semibold text-muted-foreground">User</th>
                                <th className="px-6 py-3 text-left font-semibold text-muted-foreground">Role</th>
                                <th className="px-6 py-3 text-left font-semibold text-muted-foreground">Application</th>
                                <th className="px-6 py-3 text-left font-semibold text-muted-foreground">Details</th>
                            </tr>
                        </thead>
                        <tbody>
                            {isLoading ? (
                                Array.from({ length: 10 }).map((_, i) => (
                                    <tr key={i} className="border-b border-border">
                                        <td className="px-6 py-3"><Skeleton className="h-4 w-36" /></td>
                                        <td className="px-6 py-3"><Skeleton className="h-5 w-28 rounded" /></td>
                                        <td className="px-6 py-3"><Skeleton className="h-4 w-20" /></td>
                                        <td className="px-6 py-3"><Skeleton className="h-5 w-16 rounded" /></td>
                                        <td className="px-6 py-3"><Skeleton className="h-4 w-16" /></td>
                                        <td className="px-6 py-3"><Skeleton className="h-4 w-48" /></td>
                                    </tr>
                                ))
                            ) : isError ? (
                                <tr>
                                    <td colSpan={6} className="px-6 py-12 text-center text-muted-foreground">
                                        <p role="alert">Could not load audit events.</p>
                                        <button type="button" className="mt-2 underline" onClick={() => void refetch()}>
                                            Retry
                                        </button>
                                    </td>
                                </tr>
                            ) : pagedEvents.length === 0 ? (
                                <tr>
                                    <td colSpan={6} className="px-6 py-12 text-center text-muted-foreground">
                                        No audit events found for the selected filters.
                                    </td>
                                </tr>
                            ) : (
                                pagedEvents.map((event) => {
                                    const badgeClass = EVENT_TYPE_BADGE[event.event_type] ??
                                        'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-400';
                                    const roleClass = ROLE_BADGE[event.user_role ?? ''] ??
                                        'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-400';

                                    return (
                                        <tr key={event.id} className="border-b border-border hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                                            <td className="whitespace-nowrap px-6 py-3 text-muted-foreground">
                                                {formatAuditTimestamp(event.timestamp)}
                                            </td>
                                            <td className="px-6 py-3">
                                                <span className={cn('inline-flex items-center rounded px-2 py-0.5 text-xs font-medium', badgeClass)}>
                                                    {auditEventLabel(event.event_type)}
                                                </span>
                                                {event.event_data?.synthetic === true && (
                                                    <span className="ml-2 text-xs text-muted-foreground">Demo</span>
                                                )}
                                            </td>
                                            <td className="px-6 py-3 text-foreground">
                                                {auditActorName(event)}
                                            </td>
                                            <td className="px-6 py-3">
                                                {event.user_role ? (
                                                    <span className={cn('inline-flex items-center rounded px-2 py-0.5 text-xs font-medium', roleClass)}>
                                                        {auditEventLabel(event.user_role)}
                                                    </span>
                                                ) : '--'}
                                            </td>
                                            <td className="px-6 py-3 text-muted-foreground">
                                                {event.application_id == null ? '--' : (
                                                    <a href={`/ceo/loans/${event.application_id}`} className="underline underline-offset-2">
                                                        #{event.application_id}
                                                    </a>
                                                )}
                                            </td>
                                            <td className="max-w-[300px] truncate px-6 py-3 text-foreground" title={eventDescription(event)}>
                                                {eventDescription(event)}
                                            </td>
                                        </tr>
                                    );
                                })
                            )}
                        </tbody>
                    </table>
                </div>

                {/* Pagination */}
                {(page > 0 || data?.has_more) && (
                    <div className="flex items-center justify-between border-t border-border bg-slate-50 px-6 py-3 dark:bg-slate-800/50">
                        <p className="text-sm text-muted-foreground">
                            {pagedEvents.length > 0 && `Showing events ${page * PAGE_SIZE + 1}?${page * PAGE_SIZE + pagedEvents.length}`}
                        </p>
                        <div className="flex items-center gap-2">
                            <button
                                onClick={() => setPage((p) => Math.max(0, p - 1))}
                                aria-label="Previous page"
                                disabled={page === 0 || isLoading}
                                className="inline-flex items-center rounded-md border border-border bg-white px-2 py-1 text-sm text-foreground shadow-sm hover:bg-slate-50 disabled:opacity-50 dark:bg-slate-900 dark:hover:bg-slate-800"
                            >
                                <ChevronLeft className="h-4 w-4" />
                            </button>
                            <span className="text-sm text-muted-foreground">
                                Page {page + 1}
                            </span>
                            <button
                                onClick={() => setPage((p) => p + 1)}
                                aria-label="Next page"
                                disabled={isLoading || isError || !data?.has_more}
                                className="inline-flex items-center rounded-md border border-border bg-white px-2 py-1 text-sm text-foreground shadow-sm hover:bg-slate-50 disabled:opacity-50 dark:bg-slate-900 dark:hover:bg-slate-800"
                            >
                                <ChevronRight className="h-4 w-4" />
                            </button>
                        </div>
                    </div>
                )}
            </div>

        </div>
    );
}

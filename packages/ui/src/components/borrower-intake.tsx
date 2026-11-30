import { useId, useState, type FormEvent } from 'react';
import { useBorrowerWorkflow } from '@/hooks/use-borrower-workflow';
import { useProducts } from '@/hooks/use-products';
import { EmploymentStatusSchema, LOAN_TYPE_LABELS } from '@/schemas/enums';
import type { IntakeField } from '@/services/borrower-workflow';
import type { CompletenessResponse } from '@/schemas/documents';

const EMPLOYMENT_LABELS = {
    w2_employee: 'Employee',
    self_employed: 'Self-employed',
    retired: 'Retired',
    unemployed: 'Unemployed',
    other: 'Other',
};

const LOAN_OPTIONS = Object.entries(LOAN_TYPE_LABELS);
const EMPLOYMENT_OPTIONS = EmploymentStatusSchema.options.map(
    (value) => [value, EMPLOYMENT_LABELS[value]] as const,
);
const fields: {
    key: IntakeField;
    label: string;
    options?: readonly (readonly [string, string])[];
    minimum?: number;
    maximum?: number;
    step?: string;
    help?: string;
}[] = [
    { key: 'property_address', label: 'Property address' },
    { key: 'loan_type', label: 'Loan type', options: LOAN_OPTIONS },
    { key: 'property_value', label: 'Estimated property value ($)', minimum: 0.01, step: '0.01' },
    { key: 'loan_amount', label: 'Loan amount ($)', minimum: 0.01, step: '0.01' },
    { key: 'employment_status', label: 'Employment status', options: EMPLOYMENT_OPTIONS },
    { key: 'gross_monthly_income', label: 'Gross monthly income ($)', minimum: 0, step: '0.01', help: 'If you know your annual income, divide it by 12.' },
    { key: 'monthly_debts', label: 'Monthly debt payments ($)', minimum: 0, step: '0.01', help: 'Enter 0 if you have no monthly debt.' },
    { key: 'total_assets', label: 'Total assets ($, optional)', minimum: 0, step: '0.01' },
    { key: 'credit_score', label: 'Credit score (optional)', minimum: 300, maximum: 850, step: '1' },
];
const inputStyle = 'w-full rounded-md border border-input bg-background px-3 py-2 text-sm';

export function BorrowerIntakeCard({ applicationId, checklist }: {
    applicationId: number;
    checklist: CompletenessResponse | undefined;
}) {
    const { intake, officers, save, submit } = useBorrowerWorkflow(applicationId);
    const products = useProducts();
    const fieldHelpId = useId();
    const [changed, setChanged] = useState<Partial<Record<IntakeField, string>>>({});
    const [officerId, setOfficerId] = useState('');
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const busy = save.isPending || submit.isPending;
    const detail = intake.data;
    const hasChanges = Object.keys(changed).length > 0;
    const loanAmount = Number(changed.loan_amount ?? detail?.fields.loan_amount);
    const propertyValue = Number(changed.property_value ?? detail?.fields.property_value);
    const loanType = changed.loan_type ?? detail?.fields.loan_type;
    const ltv = propertyValue > 0 ? (loanAmount / propertyValue) * 100 : undefined;
    const maxLtv = products.data?.find(({ id }) => id === loanType)?.eligibility?.max_ltv_pct;
    const ltvWarning = ltv != null && maxLtv != null && ltv > maxLtv
        ? `The loan amount is ${ltv.toFixed(1)}% of the estimated property value. This loan type allows up to ${maxLtv}%.`
        : undefined;

    async function saveOrSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (busy) return;
        const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value');
        setError('');
        setNotice('');
        const changedLtv = ['loan_amount', 'property_value', 'loan_type'].some((field) => field in changed);
        if (ltvWarning && (action === 'submit' || changedLtv)) {
            setError(ltvWarning);
            return;
        }
        try {
            if (action === 'submit' && !officerId) throw new Error('Select a loan officer.');
            const updates = Object.fromEntries(
                Object.entries(changed).map(([key, value]) => [key, value.trim() || null]),
            );
            if (Object.keys(updates).length) {
                await save.mutateAsync(updates);
                setChanged({});
                setNotice('Application details saved.');
            }
            if (action === 'submit') await submit.mutateAsync(officerId);
        } catch (reason) {
            setError(reason instanceof Error ? reason.message : 'Could not update your application.');
        }
    }

    if (intake.isPending) {
        return <p role="status" className="text-sm text-muted-foreground">Loading application details…</p>;
    }
    if (!detail) {
        return <p role="alert" className="text-sm text-destructive">Could not load application details.</p>;
    }
    if (!detail.editable) {
        return detail.assigned_officer_name ? (
            <div className="rounded-xl border border-border bg-card p-5" role="status">
                <p className="font-semibold">Assigned to {detail.assigned_officer_name} for review</p>
            </div>
        ) : null;
    }

    const missingDocs = checklist?.requirements.filter((item) => !item.is_provided) ?? [];

    return (
        <section className="rounded-xl border border-border bg-card p-5 md:p-6">
            <h2 className="text-lg font-semibold">Finish your application</h2>
            <div className="mt-2 text-sm text-muted-foreground">
                <p>{detail.borrower_name}</p>
                <p>{detail.borrower_email}</p>
            </div>
            <form className="mt-4 flex flex-col gap-5" onSubmit={saveOrSubmit}>
                {hasChanges && (
                    <p className="text-sm text-amber-700" role="status">
                        Unsaved changes. Save details to update the application summary and checklist.
                    </p>
                )}
                <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    <legend className="sr-only">Application details</legend>
                    {fields.map(({ key, label, options, minimum, maximum, step, help }) => {
                        const value = changed[key] ?? detail.fields[key] ?? '';
                        const update = (next: string) => setChanged((previous) => ({ ...previous, [key]: next }));
                        return (
                            <label className="space-y-1 text-sm font-medium" key={key}>
                                <span>{label}</span>
                                {options ? (
                                    <select aria-label={label} className={inputStyle} value={value} onChange={(event) => update(event.target.value)}>
                                        <option value="" disabled>Choose an option</option>
                                        {options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
                                    </select>
                                ) : (
                                    <input aria-label={label} aria-describedby={help ? `${fieldHelpId}-${key}` : undefined}
                                        className={inputStyle} type={step ? 'number' : 'text'}
                                        min={minimum} max={maximum} step={step} maxLength={step ? undefined : 500}
                                        value={value} onChange={(event) => update(event.target.value)} />
                                )}
                                {help && <span id={`${fieldHelpId}-${key}`} className="block text-xs text-muted-foreground">{help}</span>}
                            </label>
                        );
                    })}
                </fieldset>
                <div className="rounded-lg border border-border p-4 text-sm">
                    <p className="mb-2 font-semibold">Submit for review</p>
                    {detail.missing_fields.length > 0 && (
                        <p className="text-muted-foreground">Missing from saved details: {detail.missing_fields.join(', ')}.</p>
                    )}
                    {ltvWarning && error !== ltvWarning && <p className="text-destructive">{ltvWarning}</p>}
                    {missingDocs.length > 0 && <p className="text-muted-foreground">
                        <a href="#borrower-documents" className="font-medium underline">Upload documents</a>
                        {' '}for {missingDocs.map(({ label }) => label).join(', ')}.
                    </p>}
                    <label className="mt-3 block max-w-sm space-y-1 font-medium">
                        <span>Loan officer</span>
                        <select aria-label="Loan officer" className={inputStyle} value={officerId} disabled={busy || officers.isPending}
                            onChange={(event) => setOfficerId(event.target.value)}>
                            <option value="">Select a loan officer</option>
                            {officers.data?.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
                        </select>
                    </label>
                    {officers.isError && (
                        <div className="mt-2 flex items-center gap-2">
                            <p role="alert" className="text-destructive">Could not load loan officers.</p>
                            <button type="button" onClick={() => void officers.refetch()} disabled={officers.isFetching}
                                className="font-medium underline disabled:opacity-50">
                                Retry
                            </button>
                        </div>
                    )}
                </div>
                {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
                {notice && !error && <p role="status" className="text-sm text-muted-foreground">{notice}</p>}
                <div className="flex flex-wrap gap-3">
                    <button type="submit" value="save" disabled={busy || !hasChanges}
                        className="rounded-md border border-border px-3 py-2 text-sm font-medium disabled:opacity-50">
                        Save details
                    </button>
                    <button type="submit" value="submit" disabled={busy || !officerId || !!ltvWarning}
                        className="rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">
                        {busy ? 'Saving…' : 'Submit for review'}
                    </button>
                </div>
            </form>
        </section>
    );
}

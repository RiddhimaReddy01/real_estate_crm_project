import { z } from 'zod';
import { apiGet, apiPatch, apiPost } from '@/lib/api-client';
import { EmploymentStatusSchema, LoanTypeSchema } from '@/schemas/enums';

const AmountSchema = z.coerce.string().nullable();
const IntakeSchema = z.object({
    application_id: z.number(),
    editable: z.boolean(),
    borrower_name: z.string(),
    borrower_email: z.string(),
    assigned_officer_name: z.string().nullable(),
    missing_fields: z.array(z.string()),
    fields: z.object({
        property_address: z.string().nullable(),
        property_value: AmountSchema,
        loan_amount: AmountSchema,
        loan_type: LoanTypeSchema.nullable(),
        employment_status: EmploymentStatusSchema.nullable(),
        gross_monthly_income: AmountSchema,
        monthly_debts: AmountSchema,
        total_assets: AmountSchema,
        credit_score: AmountSchema,
    }),
});

const StaffListSchema = z.array(z.object({ id: z.string(), name: z.string() }));

export type Intake = z.infer<typeof IntakeSchema>;
export type IntakeField = keyof Intake['fields'];

export async function fetchBorrowerIntake(id: number): Promise<Intake> {
    return IntakeSchema.parse(await apiGet(`/api/applications/${id}/intake`));
}

export async function saveBorrowerIntake(id: number, fields: Partial<Record<IntakeField, string | null>>): Promise<Intake> {
    return IntakeSchema.parse(await apiPatch(`/api/applications/${id}/intake`, fields));
}

export async function submitBorrowerApplication(id: number, officerId: string): Promise<Intake> {
    return IntakeSchema.parse(await apiPost(`/api/applications/${id}/submit`, { officer_id: officerId }));
}

export async function fetchLoanOfficers() {
    return StaffListSchema.parse(await apiGet('/api/workflow/staff/loan_officer'));
}

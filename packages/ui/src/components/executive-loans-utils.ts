// This project was developed with assistance from AI tools.
import type { ApplicationResponse } from '@/schemas/applications';
import { APPLICATION_STAGE_LABELS, type ApplicationStage } from '@/schemas/enums';
import { staffName } from '@/lib/staff-names';

const underwritingStages: ApplicationStage[] = ['underwriting', 'conditional_approval'];

export function executiveStageLabel(stage: ApplicationStage): string {
    return stage === 'conditional_approval' ? 'Conditional Approval' : APPLICATION_STAGE_LABELS[stage];
}

export function formatLabel(value: string): string {
    return value.replace(/_/g, ' ').replace(/^./, (first) => first.toUpperCase());
}

export function loanOwner(application: ApplicationResponse): string {
    if (underwritingStages.includes(application.stage) && application.oversight?.assigned_underwriter) {
        return staffName(application.oversight.assigned_underwriter);
    }
    return application.assigned_to ? staffName(application.assigned_to) : 'Unassigned';
}

// This project was developed with assistance from AI tools.

import { staffName } from '@/lib/staff-names';
import type { AuditEventItem } from '@/schemas/audit';

const auditTimestampFormatter = new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
    timeZoneName: 'short',
});

export function formatAuditTimestamp(timestamp: string): string {
    const date = new Date(timestamp);
    return Number.isNaN(date.getTime()) ? timestamp : auditTimestampFormatter.format(date);
}

export function auditEventLabel(value: string): string {
    return value.replace(/_/g, ' ');
}

export function auditActorName(event: AuditEventItem): string {
    if (event.user_role === 'prospect') return 'Public user';
    if (typeof event.event_data?.from_name === 'string' && event.event_data.from_name.trim()) {
        return event.event_data.from_name;
    }
    if (!event.user_id && event.user_role === 'system') return 'System';
    return staffName(event.user_id);
}

export function isWorkflowEvent(event: AuditEventItem): boolean {
    return event.is_workflow === true;
}

export function eventDescription(event: AuditEventItem): string {
    const data = event.event_data ?? {};
    const label = auditEventLabel(event.event_type);
    if (event.event_type === 'decision' || event.event_type === 'decision_made' || event.event_type === 'decision_created') {
        const outcome = data.decision_type ?? data.decision;
        if (typeof outcome === 'string') {
            const rationale = typeof data.rationale === 'string' ? ` (${data.rationale})` : '';
            return `${auditEventLabel(outcome)}${rationale}`;
        }
    }
    if (event.event_type === 'stage_transition' && typeof data.from_stage === 'string' && typeof data.to_stage === 'string') {
        return `${auditEventLabel(data.from_stage)} to ${auditEventLabel(data.to_stage)}`;
    }
    if (event.event_type === 'application_handoff') {
        const recipient = data.to_name ?? data.to_role;
        if (typeof recipient === 'string') return `Sent to ${auditEventLabel(recipient)}`;
    }
    if (event.event_type === 'agent_tool_called' || event.event_type === 'query') {
        const tool = data.tool_name ?? data.tool ?? data.query_type;
        if (typeof tool === 'string') return auditEventLabel(tool);
    }
    if (event.event_type === 'compliance_check' && typeof data.result === 'string') {
        return `Result: ${auditEventLabel(data.result)}`;
    }
    const text = [data.description, data.message, data.detail, data.title, data.document_name, data.subject]
        .find((field): field is string => typeof field === 'string' && Boolean(field.trim()));
    if (text) return text;
    if (typeof data.condition_id === 'number') return `Condition #${data.condition_id}`;
    return label;
}

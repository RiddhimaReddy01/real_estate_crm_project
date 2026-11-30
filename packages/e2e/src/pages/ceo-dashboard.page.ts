// This project was developed with assistance from AI tools.

import type { Locator, Page } from "@playwright/test";

export class CeoDashboardPage {
    readonly page: Page;

    // Heading
    readonly heading: Locator;
    readonly subtitle: Locator;

    // Pipeline Overview card
    readonly pipelineCard: Locator;
    readonly pullThroughRate: Locator;
    readonly avgDaysToClose: Locator;
    readonly activeApplications: Locator;

    // Denial Analysis card
    readonly denialCard: Locator;
    readonly overallDenialRate: Locator;
    readonly topDenialReasons: Locator;

    // LO Performance card
    readonly loPerformanceCard: Locator;
    readonly loTable: Locator;
    readonly loTableRows: Locator;

    // Model Health card
    readonly modelHealthCard: Locator;
    readonly latencyP50: Locator;
    readonly latencyP95: Locator;
    readonly latencyP99: Locator;
    readonly monitoringUnavailable: Locator;

    // Audit Events card
    readonly auditCard: Locator;
    readonly auditTable: Locator;
    readonly auditTableHeaders: Locator;
    readonly auditTableRows: Locator;
    readonly viewFullAuditTrail: Locator;

    // Footer
    readonly disclaimer: Locator;

    constructor(page: Page) {
        this.page = page;

        this.heading = page.getByRole("heading", { name: "Executive Dashboard" });
        this.subtitle = page.getByText("Portfolio Health & Operations");

        // Scope to main content area to avoid matching agent chat messages
        const main = page.locator("main");

        this.pipelineCard = main.getByRole("heading", { name: "Pipeline Overview" });
        this.pullThroughRate = main.getByRole("heading", { name: "Pull-Through Rate" })
            .or(main.getByText("Pull-Through Rate", { exact: true })).first();
        this.avgDaysToClose = main.getByText("Avg Days to Close", { exact: true }).first();
        this.activeApplications = main.getByText("Active Applications", { exact: true }).first();

        this.denialCard = main.getByRole("heading", { name: "Denial Analysis" });
        this.overallDenialRate = main.getByText("Overall Denial Rate", { exact: true }).first();
        this.topDenialReasons = main.getByRole("heading", { name: "Top Denial Reasons" })
            .or(main.getByText("Top Denial Reasons", { exact: true })).first();

        this.loPerformanceCard = page.getByText("Loan Officer Performance");
        this.loTable = page.locator("table").filter({ has: page.getByText("Denial Rate") });
        this.loTableRows = this.loTable.locator("tbody tr");

        this.modelHealthCard = page.getByText("AI Model Health");
        this.latencyP50 = page.getByText("P50");
        this.latencyP95 = page.getByText("P95");
        this.latencyP99 = page.getByText("P99");
        this.monitoringUnavailable = page.getByText("Monitoring Unavailable");

        this.auditCard = main.getByRole("heading", { name: "Recent Audit Events" });
        this.auditTable = page.locator("table").filter({ has: page.getByText("Event Type") });
        this.auditTableHeaders = this.auditTable.locator("thead th");
        this.auditTableRows = this.auditTable.locator("tbody tr");
        this.viewFullAuditTrail = page.getByText("View Full Audit Trail");

        this.disclaimer = page.getByText("This organization, its activities and its employees are fictional");
    }

    async goto(): Promise<void> {
        await this.page.goto("/ceo");
    }
}

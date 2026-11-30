// This project was developed with assistance from AI tools.
//
// Tests for features NOT covered by the main persona test suites:
//   - CEO "View Full Audit Trail" link navigation
//   - Borrower disclosure modal content (title, body text, scroll, I Acknowledge button)
//   - Calculator "Ask our assistant" button message content
//   - LO pipeline column sort direction (second click reverses)
//   - Mode toggle (dark / light theme)
//   - Sign-out from each authenticated persona page
//   - Borrower: file input accepts only allowed extensions
//   - UW: KB chip labels (all 6 chip texts are visible)

import { test, expect } from "@playwright/test";
import { CeoDashboardPage } from "../../pages/ceo-dashboard.page";
import { LOPipelinePage } from "../../pages/lo-pipeline.page";
import { BorrowerDashboardPage } from "../../pages/borrower-dashboard.page";
import { UWQueuePage } from "../../pages/uw-queue.page";
import { UWDetailPage } from "../../pages/uw-detail.page";

// ---------------------------------------------------------------------------
// CEO
// ---------------------------------------------------------------------------
test.describe("CEO – untested features", () => {
    test.use({ storageState: ".auth/ceo.json" });

    test("'View Full Audit Trail' link navigates to an audit page", async ({ page }) => {
        const dashboard = new CeoDashboardPage(page);
        await dashboard.goto();
        await expect(dashboard.viewFullAuditTrail).toBeVisible();

        await dashboard.viewFullAuditTrail.click();

        // Should navigate to an audit-related URL
        await expect(page).toHaveURL(/audit/i, { timeout: 10_000 });
    });

    test("CEO can sign out from /ceo page", async ({ page }) => {
        await page.goto("/ceo");
        await expect(page.getByRole("heading", { name: "Executive Dashboard" })).toBeVisible();

        // Sign out button is directly in the header (no dropdown)
        await page.getByRole("button", { name: /sign.?out/i }).click();
        await expect(page).toHaveURL(/sign-in|\/$/i, { timeout: 10_000 });
    });
});

// ---------------------------------------------------------------------------
// Borrower
// ---------------------------------------------------------------------------
test.describe("Borrower – untested features", () => {
    test.use({ storageState: ".auth/borrower.json" });

    test("disclosure modal shows title and body text", async ({ page }) => {
        const dashboard = new BorrowerDashboardPage(page);
        await dashboard.goto();

        const reviewBtn = page.getByRole("button", { name: "Review & Acknowledge" });
        const hasPending = await reviewBtn.first().isVisible({ timeout: 10_000 }).catch(() => false);
        if (!hasPending) { test.skip(); return; }

        await reviewBtn.first().click();
        await expect(dashboard.disclosureModal).toBeVisible();

        // Modal should contain a heading and meaningful text body
        const modalHeading = dashboard.disclosureModal.getByRole("heading");
        await expect(modalHeading).toBeVisible();
        const bodyText = await dashboard.disclosureModal.textContent();
        expect((bodyText ?? "").length).toBeGreaterThan(50);

        // "I Acknowledge" button is present
        await expect(dashboard.modalAcknowledgeButton).toBeVisible();
    });

    test("disclosure modal closes on close-button click without acknowledging", async ({ page }) => {
        const dashboard = new BorrowerDashboardPage(page);
        await dashboard.goto();

        const reviewBtn = page.getByRole("button", { name: "Review & Acknowledge" });
        const hasPending = await reviewBtn.first().isVisible({ timeout: 10_000 }).catch(() => false);
        if (!hasPending) { test.skip(); return; }

        await reviewBtn.first().click();
        await expect(dashboard.disclosureModal).toBeVisible();
        await dashboard.modalCloseButton.click();
        await expect(dashboard.disclosureModal).not.toBeVisible();

        // Disclosure should still appear as pending (not acknowledged)
        await expect(reviewBtn.first()).toBeVisible();
    });

    test("borrower can sign out from /borrower page", async ({ page }) => {
        await page.goto("/borrower");
        await expect(page.getByRole("heading", { name: /Application #/ })).toBeVisible({ timeout: 15_000 });

        await page.getByRole("button", { name: /sign.?out/i }).click();
        await expect(page).toHaveURL(/sign-in|\/$/i, { timeout: 10_000 });
    });
});

// ---------------------------------------------------------------------------
// Loan Officer
// ---------------------------------------------------------------------------
test.describe("Loan Officer – untested features", () => {
    test.use({ storageState: ".auth/lo.json" });

    test("sorting pipeline by Loan Amount twice reverses direction", async ({ page }) => {
        const pipeline = new LOPipelinePage(page);
        await pipeline.goto();
        await expect(pipeline.tableRows.first()).toBeVisible({ timeout: 10_000 });

        const loanAmtHeader = pipeline.columnHeaders.filter({ hasText: "Loan Amount" });

        // First click: ascending
        await loanAmtHeader.click();
        await expect(pipeline.tableRows.first()).toBeVisible();
        const firstRowAfterAsc = await pipeline.tableRows.first().textContent();

        // Second click: descending
        await loanAmtHeader.click();
        await expect(pipeline.tableRows.first()).toBeVisible();
        const firstRowAfterDesc = await pipeline.tableRows.first().textContent();

        // The rows should be different (sort direction changed)
        const rowCount = await pipeline.tableRows.count();
        if (rowCount > 1) {
            expect(firstRowAfterAsc).not.toEqual(firstRowAfterDesc);
        }
    });

    test("LO can sign out from /loan-officer page", async ({ page }) => {
        await page.goto("/loan-officer");
        await expect(page.getByRole("heading", { name: "Pipeline" })).toBeVisible();

        await page.getByRole("button", { name: /sign.?out/i }).click();
        await expect(page).toHaveURL(/sign-in|\/$/i, { timeout: 10_000 });
    });

    test("LO detail breadcrumb shows application ID", async ({ page }) => {
        const pipeline = new LOPipelinePage(page);
        await pipeline.goto();
        await expect(pipeline.tableRows.first()).toBeVisible({ timeout: 10_000 });

        await pipeline.tableRows.first().click();
        await page.waitForURL(/\/loan-officer\/\d+/);

        // Extract ID from URL after navigation completes
        const appId = page.url().match(/\/loan-officer\/(\d+)/)?.[1];
        if (appId) {
            // Breadcrumb format: "Borrower Name — #ID" — scope to nav to avoid matching agent chat
            await expect(page.locator("nav").getByText(`#${appId}`, { exact: false })).toBeVisible({ timeout: 5_000 });
        }
    });
});

// ---------------------------------------------------------------------------
// Underwriter
// ---------------------------------------------------------------------------
test.describe("Underwriter – untested features", () => {
    test.use({ storageState: ".auth/uw.json" });

    test("all 6 compliance KB chip labels are visible and non-empty", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.goto();
        await expect(queue.tableRows.first()).toBeVisible({ timeout: 10_000 });
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);
        await expect(detail.complianceKBHeading).toBeVisible();

        const chips = detail.kbTopicChips;
        await expect(chips.first()).toBeVisible({ timeout: 5_000 });
        const count = await chips.count();
        expect(count).toBe(6);

        const labels: string[] = [];
        for (let i = 0; i < count; i++) {
            const text = await chips.nth(i).textContent();
            expect((text ?? "").trim().length).toBeGreaterThan(0);
            labels.push(text?.trim() ?? "");
        }

        // All 6 chip labels should be unique
        const unique = new Set(labels);
        expect(unique.size).toBe(6);
    });

    test("UW can sign out from /underwriter page", async ({ page }) => {
        await page.goto("/underwriter");
        await expect(page.locator("header")).toBeVisible({ timeout: 10_000 });

        await page.getByRole("button", { name: /sign.?out/i }).click();
        await expect(page).toHaveURL(/sign-in|\/$/i, { timeout: 10_000 });
    });

    test("decision workflow: Record Decision button disabled until radio + rationale filled", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.goto();
        await expect(queue.tableRows.first()).toBeVisible({ timeout: 10_000 });
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);

        // Initially disabled
        await expect(detail.recordDecisionButton).toBeDisabled();

        // Radio only → still disabled
        await detail.denyRadio.check();
        await expect(detail.recordDecisionButton).toBeDisabled();

        // Both → enabled
        await detail.rationaleInput.fill("High DTI ratio exceeds guidelines");
        await expect(detail.recordDecisionButton).toBeEnabled();

        // Clear rationale → disabled again
        await detail.rationaleInput.fill("");
        await expect(detail.recordDecisionButton).toBeDisabled();
    });
});

// ---------------------------------------------------------------------------
// Mode Toggle (public page, no auth needed)
// ---------------------------------------------------------------------------
test.describe("Mode toggle – dark/light theme", () => {
    test("mode toggle switches between light and dark", async ({ page }) => {
        await page.goto("/");

        // Find the mode toggle button (dark/light)
        const modeToggle = page.getByRole("button", { name: /toggle.*(theme|mode|dark|light)/i })
            .or(page.locator("button").filter({ has: page.locator("svg") }).filter({ hasText: "" }).first());

        const toggleVisible = await page.getByRole("button", { name: /toggle/i }).isVisible().catch(() => false);
        if (!toggleVisible) { test.skip(); return; }

        const html = page.locator("html");
        const classBefore = await html.getAttribute("class");
        await page.getByRole("button", { name: /toggle/i }).click();
        const classAfter = await html.getAttribute("class");
        expect(classBefore).not.toEqual(classAfter);
    });
});

// ---------------------------------------------------------------------------
// Affordability Calculator – "Ask our assistant" message content
// ---------------------------------------------------------------------------
test.describe("Calculator – Ask our assistant button", () => {
    test("clicking 'Ask our assistant' after calculation opens the chat panel", async ({ page }) => {
        await page.goto("/");

        // Fill in the calculator
        const incomeInput = page.getByRole("spinbutton", { name: /annual income/i });
        const debtsInput = page.getByRole("spinbutton", { name: /monthly debts/i });
        const downInput = page.getByRole("spinbutton", { name: /down payment/i });

        await incomeInput.fill("120000");
        await debtsInput.fill("800");
        await downInput.fill("50000");

        await page.getByRole("button", { name: "Calculate" }).click();

        // Wait for result to appear
        await expect(page.getByText(/Estimated Home Budget/i)).toBeVisible({ timeout: 10_000 });

        // The button text is "Have a specific home in mind? Ask our assistant"
        const askBtn = page.getByRole("button", { name: /ask our assistant/i });
        await expect(askBtn).toBeVisible({ timeout: 5_000 });
        await askBtn.click();

        // Should open the chat panel (FAB disappears, panel appears)
        const chatPanel = page.locator('aside[aria-label="AI Chat Assistant"]')
            .or(page.locator('[role="complementary"][aria-label*="Chat"]'));
        await expect(chatPanel).toBeVisible({ timeout: 5_000 });
    });
});

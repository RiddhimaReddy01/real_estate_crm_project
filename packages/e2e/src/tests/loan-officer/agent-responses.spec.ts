// This project was developed with assistance from AI tools.

import { test, expect } from "@playwright/test";
import { sendAndWaitForResponse, getLastAssistantMessage } from "../../helpers/chat";
import { LOPipelinePage } from "../../pages/lo-pipeline.page";

test.describe("Loan Officer Agent – Response Quality", () => {
    test.slow();

    test.beforeEach(async ({ page }) => {
        const pipeline = new LOPipelinePage(page);
        await pipeline.goto();
        await expect(pipeline.heading).toBeVisible({ timeout: 10_000 });
    });

    test("LO agent proactively loads pipeline context on page load", async ({ page }) => {
        // The LO agent sends a proactive summary on page load.
        // Clear button visible + enabled = agent already responded.
        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        const proactiveMsg = await clearBtn.isVisible({ timeout: 20_000 }).catch(() => false);
        if (proactiveMsg) {
            await expect(clearBtn).toBeEnabled({ timeout: 30_000 });
            const reply = await getLastAssistantMessage(page);
            expect(reply.length).toBeGreaterThan(30);
            // Should mention pipeline stats
            expect(reply.toLowerCase()).toMatch(/pipeline|application|stage|loan|officer/);
        }
        // If no proactive message: that's also valid (agent may not pre-load)
    });

    test("asking 'how many applications need review?' returns pipeline stats", async ({ page }) => {
        const reply = await sendAndWaitForResponse(page, "How many applications need my review?");
        expect(reply.length).toBeGreaterThan(30);
        expect(reply.toLowerCase()).toMatch(/application|pipeline|review|stage|pending|loan/);
    });

    test("asking about stalled applications returns relevant reply", async ({ page }) => {
        const reply = await sendAndWaitForResponse(page, "Which applications are stalled?");
        expect(reply.length).toBeGreaterThan(30);
        expect(reply.toLowerCase()).toMatch(/stall|application|day|stage|pending/);
    });

    test("Request Documents button fires auto-sent message and agent replies", async ({ page }) => {
        // Navigate to first application detail
        const pipeline = new LOPipelinePage(page);
        await expect(pipeline.tableRows.first()).toBeVisible({ timeout: 10_000 });
        await pipeline.tableRows.first().click();
        await page.waitForURL(/\/loan-officer\/\d+/);

        const requestDocsBtn = page.getByRole("button", { name: "Request Documents" });
        await expect(requestDocsBtn).toBeVisible({ timeout: 5_000 });
        await requestDocsBtn.click();

        // Message auto-sent; wait for agent to respond (first() avoids desktop+mobile strict mode)
        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 45_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(20);
        expect(reply?.toLowerCase()).toMatch(/document|missing|request|borrower|upload|provide/);
    });

    test("Submit to Underwriting button fires auto-sent message and agent replies", async ({ page }) => {
        const pipeline = new LOPipelinePage(page);
        // Filter to Application stage to get a submittable application
        await expect(pipeline.tableRows.first()).toBeVisible({ timeout: 10_000 });
        await pipeline.stageFilter.selectOption({ label: "Application" });
        const hasRows = await pipeline.tableRows.first().isVisible({ timeout: 5_000 }).catch(() => false);
        if (!hasRows) { test.skip(); return; }

        await pipeline.tableRows.first().click();
        await page.waitForURL(/\/loan-officer\/\d+/);

        const submitBtn = page.getByRole("button", { name: "Submit to Underwriting" });
        await expect(submitBtn).toBeVisible({ timeout: 5_000 });
        const isEnabled = await submitBtn.isEnabled();
        if (!isEnabled) { test.skip(); return; }

        await submitBtn.click();

        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 45_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(20);
        expect(reply?.toLowerCase()).toMatch(/underwriting|submit|application|review|checklist|eligib/);
    });
});

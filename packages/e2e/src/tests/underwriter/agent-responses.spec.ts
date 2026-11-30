// This project was developed with assistance from AI tools.

import { test, expect } from "@playwright/test";
import { sendAndWaitForResponse } from "../../helpers/chat";
import { UWQueuePage } from "../../pages/uw-queue.page";
import { UWDetailPage } from "../../pages/uw-detail.page";

test.describe("Underwriter Agent – Response Quality", () => {
    test.slow();

    test.beforeEach(async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.goto();
        await expect(queue.tableRows.first()).toBeVisible({ timeout: 10_000 });
    });

    test("asking about pending queue returns relevant reply", async ({ page }) => {
        const reply = await sendAndWaitForResponse(page, "How many applications are pending review?");
        expect(reply.length).toBeGreaterThan(30);
        expect(reply.toLowerCase()).toMatch(/application|pending|queue|review|underwriting/);
    });

    test("Run Assessment button fires auto-sent message and agent replies with risk content", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);
        await expect(detail.runAssessmentButton).toBeVisible({ timeout: 5_000 });
        await detail.runAssessmentButton.click();

        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 90_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(30);
        expect(reply?.toLowerCase()).toMatch(/risk|assessment|credit|dti|ltv|income|debt|collateral|capacity/);
    });

    test("Issue New Condition button fires auto-sent message and agent replies", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);
        await expect(detail.issueConditionButton).toBeVisible({ timeout: 5_000 });
        await detail.issueConditionButton.click();

        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 45_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(20);
        expect(reply?.toLowerCase()).toMatch(/condition|issue|require|document|provide/);
    });

    test("all 6 compliance KB topic chips are visible and all fire chat-prefill events", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);
        await expect(detail.complianceKBHeading).toBeVisible();

        const chips = detail.kbTopicChips;
        const count = await chips.count();
        expect(count).toBe(6);

        // Click each chip and verify it fires a chat-prefill event
        for (let i = 0; i < count; i++) {
            const chip = chips.nth(i);
            const chipText = await chip.textContent();

            const prefillPromise = page.evaluate(() => {
                return new Promise<string>((resolve, reject) => {
                    const t = setTimeout(() => reject(new Error("chat-prefill timeout")), 5_000);
                    window.addEventListener("chat-prefill", ((e: CustomEvent) => {
                        clearTimeout(t);
                        resolve(e.detail.message as string);
                    }) as EventListener, { once: true });
                });
            });

            await chip.click();
            const msg = await prefillPromise;
            expect(msg.toLowerCase()).toMatch(/compliance|kb|regulation|rule|check/i);
            // Log chip name for visibility
            void chipText;
        }
    });

    test("KB chip click then agent replies with compliance content", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);
        await detail.kbTopicChips.first().click();

        // Auto-sent message should appear
        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 45_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(30);
        expect(reply?.toLowerCase()).toMatch(/compliance|regulation|rule|act|law|fair|lending|ecoa|hmda/);
    });

    test("Record Decision with Approve + rationale fires auto-sent message and agent replies", async ({ page }) => {
        const queue = new UWQueuePage(page);
        await queue.tableRows.first().click();
        await page.waitForURL(/\/underwriter\/\d+/, { timeout: 15_000 });

        const detail = new UWDetailPage(page);
        await detail.approveRadio.check();
        await detail.rationaleInput.fill("Strong credit history, low DTI, good LTV ratio");

        await expect(detail.recordDecisionButton).toBeEnabled({ timeout: 5_000 });
        await detail.recordDecisionButton.click();

        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 45_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(20);
        expect(reply?.toLowerCase()).toMatch(/approv|decision|record|confirm|application/);
    });
});

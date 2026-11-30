// This project was developed with assistance from AI tools.

import { test, expect } from "@playwright/test";
import { sendAndWaitForResponse, getLastAssistantMessage } from "../../helpers/chat";

test.describe("Borrower Agent – Response Quality", () => {
    test.slow(); // allow extra time for LLM streaming

    test.beforeEach(async ({ page }) => {
        await page.goto("/borrower");
        await expect(page.getByRole("heading", { name: /Application #/ })).toBeVisible({ timeout: 15_000 });
    });

    test("agent proactively greets or is ready on page load", async ({ page }) => {
        // Borrower agent may or may not send a proactive message; either an empty-state
        // "How can I help?" or a greeting is fine. Just assert the sidebar is connected.
        const online = page.locator('aside[aria-label="Chat Assistant"]').getByText("Online");
        await expect(online).toBeVisible({ timeout: 15_000 });
    });

    test("asking about application status returns a non-empty reply with relevant content", async ({ page }) => {
        const reply = await sendAndWaitForResponse(page, "What is the status of my application?");
        expect(reply.length).toBeGreaterThan(30);
        // Should mention application, status, or stage
        expect(reply.toLowerCase()).toMatch(/application|status|stage|loan|mortgage/);
    });

    test("asking about required documents returns a helpful reply", async ({ page }) => {
        const reply = await sendAndWaitForResponse(page, "What documents do I still need to submit?");
        expect(reply.length).toBeGreaterThan(30);
        expect(reply.toLowerCase()).toMatch(/document|upload|submit|missing|required/);
    });

    test("asking about next steps returns a helpful reply", async ({ page }) => {
        const reply = await sendAndWaitForResponse(page, "What are my next steps?");
        expect(reply.length).toBeGreaterThan(30);
        expect(reply.toLowerCase()).toMatch(/step|next|action|complete|review|condition/);
    });

    test("Respond button on condition fires auto-sent message and agent replies", async ({ page }) => {
        const respondButton = page.getByRole("button", { name: "Respond" }).first();
        const hasRespond = await respondButton.isVisible({ timeout: 5_000 }).catch(() => false);
        if (!hasRespond) {
            test.skip();
            return;
        }

        await respondButton.click();
        // Auto-send fires: wait for user message in chat
        await expect(page.getByText(/condition/i).first()).toBeVisible({ timeout: 10_000 });

        // Wait for agent reply (use first() — desktop + mobile each render a clear button)
        const clearBtn = page.locator('button[aria-label="Clear chat history"]').first();
        await expect(clearBtn).toBeEnabled({ timeout: 45_000 });

        const assistantMsg = page
            .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
            .last();
        const reply = await assistantMsg.textContent();
        expect((reply ?? "").length).toBeGreaterThan(20);
        expect(reply?.toLowerCase()).toMatch(/condition|document|respond|provide|information/);
    });
});

// This project was developed with assistance from AI tools.

import { test, expect } from "@playwright/test";
import { LandingPage } from "../../pages/landing.page";

test.describe("Public Agent – Response Quality", () => {
    test.slow(); // allow extra time for LLM streaming

    let landing: LandingPage;

    test.beforeEach(async ({ page }) => {
        landing = new LandingPage(page);
        await landing.goto();
        await expect(landing.chatFab).toBeVisible({ timeout: 10_000 });
        await landing.chatFab.click();
        await expect(landing.chatPanel).toBeVisible();
    });

    test("suggestion chip 'What loan products do you offer?' triggers non-empty agent reply", async ({ page }) => {
        const chip = page.getByRole("button", { name: "What loan products do you offer?" });
        await expect(chip).toBeVisible({ timeout: 10_000 });
        await chip.click();

        // Wait for the user message to appear
        await expect(page.getByText("What loan products do you offer?")).toBeVisible({ timeout: 5_000 });

        const assistantMsgs = page.locator('aside[aria-label="AI Chat Assistant"] .justify-start p.whitespace-pre-wrap');
        await expect(assistantMsgs.last()).not.toBeEmpty({ timeout: 45_000 });
        const reply = await assistantMsgs.last().textContent();
        expect(reply?.length).toBeGreaterThan(20);
    });

    test("suggestion chip 'How much home can I afford?' triggers non-empty agent reply", async ({ page }) => {
        const chip = page.getByRole("button", { name: "How much home can I afford?" });
        await expect(chip).toBeVisible({ timeout: 10_000 });
        await chip.click();

        await expect(page.getByText("How much home can I afford?")).toBeVisible({ timeout: 5_000 });

        const assistantMsgs = page.locator('aside[aria-label="AI Chat Assistant"] .justify-start p.whitespace-pre-wrap');
        await expect(assistantMsgs.last()).not.toBeEmpty({ timeout: 45_000 });
        const reply = await assistantMsgs.last().textContent();
        expect(reply?.length).toBeGreaterThan(20);
    });

    test("suggestion chip 'Compare fixed vs adjustable rates' triggers non-empty agent reply", async ({ page }) => {
        const chip = page.getByRole("button", { name: "Compare fixed vs adjustable rates" });
        await expect(chip).toBeVisible({ timeout: 10_000 });
        await chip.click();

        await expect(page.getByText("Compare fixed vs adjustable rates")).toBeVisible({ timeout: 5_000 });

        const assistantMsgs = page.locator('aside[aria-label="AI Chat Assistant"] .justify-start p.whitespace-pre-wrap');
        await expect(assistantMsgs.last()).not.toBeEmpty({ timeout: 45_000 });
        const reply = await assistantMsgs.last().textContent();
        expect(reply?.length).toBeGreaterThan(20);
    });

    test("typing a custom question gets a non-empty reply", async ({ page }) => {
        const input = page.locator('input[placeholder="Type your message..."]');
        await input.fill("What are your current mortgage rates?");
        await page.keyboard.press("Enter");

        await expect(page.getByText("What are your current mortgage rates?")).toBeVisible({ timeout: 5_000 });

        const assistantMsgs = page.locator('aside[aria-label="AI Chat Assistant"] .justify-start p.whitespace-pre-wrap');
        await expect(assistantMsgs.last()).not.toBeEmpty({ timeout: 45_000 });
        const reply = await assistantMsgs.last().textContent();
        expect(reply?.length).toBeGreaterThan(20);
    });
});

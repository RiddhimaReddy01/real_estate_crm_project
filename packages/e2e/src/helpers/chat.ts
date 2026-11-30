// This project was developed with assistance from AI tools.

import { expect, type Page } from "@playwright/test";

/**
 * Ensure the chat sidebar textarea is visible on desktop.
 * On mobile the sidebar is hidden behind a FAB -- click it first.
 */
export async function ensureSidebarVisible(page: Page): Promise<void> {
    const textarea = page.locator('textarea[placeholder="Type your message..."]').first();
    const isVisible = await textarea.isVisible().catch(() => false);
    if (!isVisible) {
        const fab = page.locator('button[aria-label="Open chat assistant"]');
        if (await fab.isVisible()) await fab.click();
    }
}

/**
 * Send a chat message and wait for the agent to finish streaming.
 * Returns the text of the last assistant message.
 *
 * @param timeout  How long to wait for the agent to finish responding (ms).
 *                 LLM responses can be slow; default 45 s.
 */
export async function sendAndWaitForResponse(
    page: Page,
    message: string,
    timeout = 45_000,
): Promise<string> {
    await ensureSidebarVisible(page);

    const textarea = page.locator('textarea[placeholder="Type your message..."]').first();
    const sendButton = page.locator('button[aria-label="Send message"]').first();
    // Desktop + mobile each render a clear button — use first() to avoid strict mode
    const clearButton = page.locator('button[aria-label="Clear chat history"]').first();

    await textarea.fill(message);
    await sendButton.click();

    // Wait for send button to become disabled (streaming started)
    await expect(sendButton).toBeDisabled({ timeout: 10_000 });

    // Wait for streaming to end: clear button re-enables
    await expect(clearButton).toBeEnabled({ timeout });

    // Return last assistant message text
    const lastAssistant = page
        .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
        .last();
    return (await lastAssistant.textContent()) ?? "";
}

/**
 * Get the text content of the last assistant message already on screen
 * (for cases where the agent proactively sent a response on page load).
 */
export async function getLastAssistantMessage(page: Page): Promise<string> {
    // Wait for streaming to settle first
    const clearButton = page.locator('button[aria-label="Clear chat history"]').first();
    if (await clearButton.isVisible()) {
        await expect(clearButton).toBeEnabled({ timeout: 30_000 });
    }
    const last = page
        .locator('[data-chat-messages] > div.justify-start p.whitespace-pre-wrap')
        .last();
    return (await last.textContent()) ?? "";
}

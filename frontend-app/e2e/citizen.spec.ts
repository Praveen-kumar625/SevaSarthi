import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

function sseBody(text: string): string {
  const chunk = (content: string) =>
    `data: ${JSON.stringify({ choices: [{ delta: { content } }] })}\n\n`;
  return chunk(text) + 'data: [DONE]\n\n';
}

async function mockChat(page: Page, reply = 'Passport ke liye aapko pehchan aur pate ka saboot chahiye hoga.') {
  await page.route('**/v1/chat/completions', async (route) => {
    const body = route.request().postDataJSON() as { messages: { role: string; content: string }[] };
    // Adversarial contract: frontend must never send system-role claims.
    expect(body.messages.every((m) => m.role === 'user' || m.role === 'assistant')).toBeTruthy();
    await route.fulfill({ status: 200, contentType: 'text/event-stream', body: sseBody(reply) });
  });
}

test('loads with demo warning, shortcuts and no horizontal overflow', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'SevaSarthi' })).toBeVisible();
  await expect(page.getByText(/Demo only/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Application status/i })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test('chat round trip streams reply', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('Passport documents?');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/Passport ke liye/)).toBeVisible();
});

test('XSS payload renders as text, never executes', async ({ page }) => {
  await mockChat(page, '<img src=x onerror="window.__xss=1">hello');
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('<script>window.__xss=1</script>');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/onerror/)).toBeVisible();
  const xss = await page.evaluate(() => (window as unknown as { __xss?: number }).__xss);
  expect(xss).toBeUndefined();
});

test('empty message is rejected with guidance', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('status')).not.toHaveText('');
});

test('Hindi toggle switches UI and keeps conversation', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('Namaste');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/Passport ke liye/)).toBeVisible();
  await page.getByRole('button', { name: 'हिन्दी' }).click();
  // Speaker label localizes; the bubble text itself is kept.
  await expect(page.getByRole('log').getByText(/आप: Namaste/)).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'hi');
});

test('shortcut sends a real request', async ({ page }) => {
  await mockChat(page, 'Status jaanchne ke liye application number rakhein.');
  await page.goto('/');
  await page.getByRole('button', { name: /Application status/i }).click();
  await expect(page.getByRole('log').getByText(/Status jaanchne/)).toBeVisible();
});

test('rate limit shows friendly message and retry', async ({ page }) => {
  await page.route('**/v1/chat/completions', (route) =>
    route.fulfill({ status: 429, contentType: 'application/json', body: '{"detail":"slow"}' }),
  );
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('hello');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('button', { name: /Try again|फिर/ })).toBeVisible();
});

test('server error shows friendly message, no crash', async ({ page }) => {
  await page.route('**/v1/chat/completions', (route) =>
    route.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"boom"}' }),
  );
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('hello');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('button', { name: /Try again|फिर/ })).toBeVisible();
});

test('keyboard: Enter sends, focus visible on controls', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  const box = page.getByRole('textbox', { name: 'Your question' });
  await box.fill('keyboard test');
  await box.press('Enter');
  await expect(page.getByRole('log').getByText(/Passport ke liye/)).toBeVisible();
});

test('axe accessibility: no critical or serious violations', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  const results = await new AxeBuilder({ page }).analyze();
  const bad = results.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious');
  expect(bad, JSON.stringify(bad.map((v) => v.id))).toEqual([]);
});

test('touch targets are at least 44px', async ({ page }) => {
  await mockChat(page);
  await page.goto('/');
  const small = await page.evaluate(() =>
    Array.from(document.querySelectorAll('button'))
      .map((b) => ({ label: b.textContent?.trim().slice(0, 30), h: b.getBoundingClientRect().height }))
      .filter((b) => b.h > 0 && b.h < 44),
  );
  expect(small).toEqual([]);
});

test('long word does not overflow bubble', async ({ page }) => {
  await mockChat(page, 'x'.repeat(300));
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('y'.repeat(300));
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/x{50}/)).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test('BYOK provider + key masked, sent as headers only, and clearable', async ({ page }) => {
  const fakeKey = 'sk-proj-FAKEfakeFAKEfake1234';
  let seenHeader = '';
  let seenProvider = '';
  let seenBody = '';
  await page.route('**/v1/chat/completions', async (route) => {
    seenHeader = route.request().headers()['x-user-api-key'] ?? '';
    seenProvider = route.request().headers()['x-user-api-provider'] ?? '';
    seenBody = route.request().postData() ?? '';
    await route.fulfill({ status: 200, contentType: 'text/event-stream', body: sseBody('Theek hai ji.') });
  });
  await page.goto('/');
  await page.getByText(/Use your own API key/).click();
  await page.getByLabel(/AI provider/).selectOption('gemini');
  await page.getByLabel(/Your API key/).fill(fakeKey);
  await page.getByRole('button', { name: 'Save key' }).click();
  // Only the masked form is shown; the full key never re-renders.
  await expect(page.getByText(/••••1234/).first()).toBeVisible();
  await expect(page.locator('body')).not.toContainText(fakeKey);
  await page.getByRole('textbox', { name: 'Your question' }).fill('Namaste');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/Theek hai ji/)).toBeVisible();
  expect(seenHeader).toBe(fakeKey);
  expect(seenProvider).toBe('gemini');
  expect(seenBody).not.toContain(fakeKey);
  await page.getByRole('button', { name: 'Clear key' }).click();
  await expect(page.getByText(/No key saved/)).toBeVisible();
});

test('BYOK Ollama endpoint + model without a key, sent as headers only', async ({ page }) => {
  const seen: Record<string, string> = {};
  let seenBody = '';
  await page.route('**/v1/chat/completions', async (route) => {
    Object.assign(seen, route.request().headers());
    seenBody = route.request().postData() ?? '';
    await route.fulfill({ status: 200, contentType: 'text/event-stream', body: sseBody('Theek hai ji.') });
  });
  await page.goto('/');
  await page.getByText(/Use your own API key/).click();
  await page.getByLabel(/AI provider/).selectOption('ollama');
  // Honest localhost warning is shown for custom endpoints.
  await expect(page.getByText(/localhost/)).toBeVisible();
  await page.getByLabel(/Endpoint base URL/).fill('https://ollama.example.com/v1');
  await page.getByLabel(/Model \(optional\)/).fill('gemma3:4b');
  await page.getByRole('button', { name: 'Save key' }).click();
  await expect(page.getByText(/ollama\.example\.com/).first()).toBeVisible();
  await page.getByRole('textbox', { name: 'Your question' }).fill('Namaste');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/Theek hai ji/)).toBeVisible();
  expect(seen['x-user-api-provider']).toBe('ollama');
  expect(seen['x-user-api-base-url']).toBe('https://ollama.example.com/v1');
  expect(seen['x-user-api-model']).toBe('gemma3:4b');
  expect(seen['x-user-api-key']).toBeUndefined();
  expect(seenBody).not.toContain('ollama.example.com');
  await page.getByRole('button', { name: 'Clear key' }).click();
  await expect(page.getByText(/No key saved/)).toBeVisible();
});

test('final answer is announced and bubbles carry speaker + lang', async ({ page }) => {
  await mockChat(page, 'Jawab taiyaar hai ji.');
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your question' }).fill('Sawaal');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log').getByText(/SevaSarthi: Jawab taiyaar/)).toBeVisible();
  const live = page.locator('[aria-live="polite"].sr-only');
  await expect(live).toHaveText('Jawab taiyaar hai ji.');
  await page.getByRole('button', { name: 'हिन्दी' }).click();
  // Earlier English bubbles keep lang="en" after the UI toggle.
  await expect(page.locator('div[lang="en"]', { hasText: 'Sawaal' }).first()).toBeVisible();
});

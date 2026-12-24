// Choose a city from the list and from the picker; the hero, the list and the URL follow.
import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';

const fixture = (name: string): unknown => JSON.parse(readFileSync(`src/test/fixtures/${name}.json`, 'utf8'));
const FORECAST: Record<string, string> = { Jaipur: 'forecast-jaipur', Delhi: 'forecast-delhi', Hyderabad: 'forecast-hyderabad' };
const PATHS: Record<string, string> = {
  '/api/v1/cities': 'cities', '/api/v1/overview': 'overview', '/api/v1/history': 'history-jaipur-30',
  '/api/v1/performance': 'performance', '/api/v1/health': 'health',
};

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const name = url.pathname === '/api/v1/forecast' ? FORECAST[url.searchParams.get('city') ?? ''] : PATHS[url.pathname];
    if (!name) return route.fulfill({ status: 404, json: { detail: 'not in the test fixtures' } });
    return route.fulfill({ json: fixture(name) });
  });
});

test('choosing a city updates the hero, the list and the URL', async ({ page }) => {
  await page.goto('/');
  const number = page.locator('.hero-number');
  await expect(number).toHaveText('150');
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Tomorrow, Thursday, 24 December');

  // from the list of all cities
  await page.locator('.cities').getByRole('link', { name: /Delhi/ }).click();
  await expect(number).toHaveText('324');
  await expect(page).toHaveURL(/\?city=Delhi$/);
  await expect(page.getByLabel('City')).toHaveValue('Delhi');
  await expect(page.locator('.cities [aria-current="true"]')).toContainText('Delhi');
  // keyboard focus moves to the new forecast's heading
  await expect(page.getByRole('heading', { level: 1 })).toBeFocused();

  // from the picker at the top, by keyboard
  await page.getByLabel('City').selectOption('Hyderabad');
  await expect(number).toHaveText('82');
  await expect(page).toHaveURL(/\?city=Hyderabad$/);

  // the browser's back button goes to the previous city
  await page.goBack();
  await expect(number).toHaveText('324');
});

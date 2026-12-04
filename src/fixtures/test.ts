import { test as base } from '@playwright/test';
import { env, type Credentials } from '../config/env';
import { LoginPage } from '../pages/LoginPage';

interface Fixtures {
  loginPage: LoginPage;
  credentials: Credentials;
}

export const test = base.extend<Fixtures>({
  loginPage: async ({ page }, use) => {
    await use(new LoginPage(page));
  },
  credentials: async ({}, use) => {
    await use(env.credentials);
  },
});

export { expect } from '@playwright/test';

import { defineConfig } from '@playwright/test';

// Lists/type-checks the generated spec scaffolds. There is no real app to run them against;
// CI verifies they type-check (`tsc --noEmit`) and are enumerable (`playwright test --list`).
export default defineConfig({
  testDir: './generated',
});

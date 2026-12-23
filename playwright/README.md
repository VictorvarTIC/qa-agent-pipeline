# Generated Playwright specs

`qa-pipeline autotest` turns the manual test cases into Playwright/TypeScript spec scaffolds under
`generated/`. Each case becomes a `test.fixme` placeholder to be implemented against the real app.

There is no application to run here, so "valid" means two checks, both run in CI:

```bash
cd playwright
npm install
npm run typecheck   # tsc --noEmit
npx playwright install chromium
npm run list        # playwright test --list
```

Regenerate the specs from the demo cases:

```bash
qa-pipeline autotest
```

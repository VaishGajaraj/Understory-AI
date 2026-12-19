# Modern TypeScript Monorepo: Tools and Techniques

A general playbook taken from the Hanover codebase (a FinTech platform built with Bun + Turborepo + Next.js + Supabase + tRPC + SST). A monorepo keeps many apps and libraries in one repository. Each section explains a tool or technique, why it is used, and how to use it in your own projects.

---

## 1. Guiding Ideas

- **As simple as possible, but no simpler.** Small, separate, easy-to-read code beats clever layers.
- **Move fast; code speed comes second.** In early projects, make it easy to change things quickly.
- **Leave no fallbacks behind.** When you upgrade or replace code, delete the old version. Unused code paths make everything harder to follow.
- **Sameness over novelty.** Every package in the repo uses the same script names (`lint`, `typecheck`, `test`), the same base configs and the same export style, so tools work the same everywhere.

---

## 2. Monorepo Basics

### Structure

```
repo/
├── apps/          # deployable things
│   ├── app/       # Next.js frontend
│   ├── api/       # serverless backend (SST)
│   ├── cli/       # operational scripts (bash + bun)
│   └── supabase/  # database migrations & config
├── packages/      # shared libraries
│   ├── lib/       # core domain logic (framework-agnostic)
│   ├── db/        # generated database types + schema
│   ├── trpc/      # API layer (routers, procedures, middleware)
│   ├── ui/        # design system
│   ├── formatters/# pure formatting utilities
│   └── typescript-config/  # shared tsconfig + test harness
├── turbo.json     # task orchestration
├── biome.json     # lint + format
├── knip.json      # dead code detection
└── lefthook.yml   # git hooks
```

**Rule of thumb:** apps depend on packages, never the other way round. Packages depend on each other in one set direction (see §4).

### Bun as package manager + runtime

Bun installs packages and also runs the code.

- `"packageManager": "bun@x.y.z"` in the root `package.json`, `engines.node >= 22`.
- Workspaces: `"workspaces": ["apps/*", "packages/*", "!packages/template"]`. The `!` leaves out scaffold templates (starter copies for new packages), so they are never installed as real dependencies.
- `bunfig.toml` with `[install] linker = "hoisted"` and `[test] preload = [...]` for test setup that applies everywhere.
- Bun also runs scripts: one-off TS scripts run directly with `bun run script.ts`, with no build step.

### Turborepo for running tasks

Turborepo runs tasks across all packages in the right order. Key `turbo.json` techniques:

- **`globalEnv` allowlist**: list every environment variable that tasks depend on, so caching is correct. A variable left off the list can quietly stop the cache from noticing a change.
- **`globalDependencies`**: `["package.json", "packages/typescript-config/base.json"]`. Changing shared config clears all caches.
- **Task graph**: `build` and `typecheck` use `"dependsOn": ["^build"]` / `["^typecheck"]` (the packages they depend on go first); `dev` is `"cache": false, "persistent": true`.
- Packages extend the root config with `"extends": ["//"]` in their own `turbo.json`.
- Root scripts just pass the job on: `"build": "turbo run build"`, `"typecheck": "turbo run typecheck"` (plus a short alias `"tc"`).

---

## 3. Code Quality Tools

One tool per job, all fast, all enforced:

| Tool | Job | Notes |
|---|---|---|
| **Biome** | Lint (find likely mistakes) + format (replaces ESLint + Prettier) | One config, very fast |
| **tsgo / tsc** | Typecheck (`--noEmit`) | The real check that the code is correct |
| **knip** | Find unused files, exports, dependencies | Run now and then |
| **syncpack** | Keep dependency versions the same across workspaces | `list-mismatches` / `fix-mismatches` |
| **lefthook** | Git pre-commit hooks (checks that run before each commit) | Runs Biome on staged files only |
| **bun test** | Unit tests | Built-in runner, no Jest |

### Biome techniques worth copying

- Style baseline: 2-space indent, 100-char lines, single quotes, `semicolons: "asNeeded"`, LF line endings.
- `domains: { next: "recommended", react: "recommended" }` for rules that know the framework.
- **Enforce file names with the linter**: `useFilenamingConvention` with `kebab-case`. No debates, no drift.
- **Enforce architecture with `noRestrictedImports` overrides.** This is the best technique here. Overrides for each folder turn circular dependencies (two packages importing each other) and broken layer rules into lint errors, for example:
  - `packages/lib` may not import `@yourorg/trpc` or `@yourorg/ui` (circular dep).
  - Packages may not import themselves through their own export alias ("breaks type checking — use relative import").
  - The app may not import server-only packages (`@yourorg/ai`).
- Sort imports with `assist.actions.source.organizeImports`, in groups: built-ins/external → `@yourorg/**` → blank line → local.
- `vcs.useIgnoreFile: true` so Biome skips what `.gitignore` lists.

### lefthook pre-commit

```yaml
pre-commit:
  parallel: true
  commands:
    biome:
      glob: "*.{js,ts,cjs,mjs,jsx,tsx,json,jsonc}"
      run: bun biome check --write --no-errors-on-unmatched --files-ignore-unknown=true {staged_files}
      stage_fixed: true   # auto-stages the fixes — commits are always formatted
```

Keep the hook to formatting only, so it stays fast. Leave typecheck and tests to CI (the automatic checks on the server).

### knip

- Mark script folders as entry points (`"apps/cli": { "entry": ["bun/**/*.ts"] }`) so operations scripts are not flagged as dead code.
- Keep an explicit `ignoreDependencies` list for packages loaded indirectly (postcss, tailwind, test DOM libraries).

---

## 4. Shared Package Design

### Subpath exports that point at source

Internal packages skip the build step. Their `exports` maps point straight at `.ts` source:

```jsonc
// packages/ui/package.json
"exports": {
  "./globals.css":  "./src/globals.css",
  "./lib/*":        { "default": "./src/lib/*.ts" },
  "./primitives/*": { "default": ["./src/primitives/*.tsx", "./src/primitives/*.ts"] }
}
```

Code that uses the package imports only the piece it needs (`@yourorg/ui/primitives/button`). This keeps bundles small and makes usage easy to search. Arrays in the export target let both `foo.ts` and `foo/index.ts` resolve.

### One set dependency direction

```
formatters (pure, depends on nothing internal)
   ↑
lib (core domain logic; consumes db types)
   ↑
trpc, ui, email, ai
   ↑
apps
```

Write this into Biome `noRestrictedImports` (see §3) so it cannot wear away.

### A `typescript-config` package as the shared toolset

More than tsconfig: it is the shared "typecheck + test setup" package.

- `base.json`: everything strict (`strict`, `noUnusedLocals/Parameters`, `noFallthroughCasesInSwitch`, `noImplicitOverride`), `module/target: ESNext`, `moduleResolution: Bundler`, `isolatedModules`, `skipLibCheck`.
- Variants: `react-library.json` (adds `jsx: react-jsx`), `nextjs.json` (Next plugin, `noEmit`, `jsx: preserve`).
- Ships shared test setup files (`test/setup.ts`, `test/ui-setup.ts`) and owns the test dev dependencies (happy-dom, jest-dom matchers), so every package's `bunfig.toml` can just `preload` them.

### Starting new packages

`turbo generate workspace --copy @yourorg/template --name` copies a template package to start a new one with the standard scripts, exports and config in place. Leave the template out of workspaces (`!packages/template`).

---

## 5. Database Layer (Supabase + Drizzle)

### The database is the source of truth; types are generated from it

The schema lives in raw SQL migrations (files that change the database step by step). All TypeScript types are *generated* from the database:

1. **Migrations**: raw SQL files named with a timestamp (`YYYYMMDDHHMMSS_name.sql`), made with `supabase migration new` or `supabase db diff --local -f` (this compares your local database with the migrations and writes the new migration for you).
2. **Type generation** (one script, run through the root `sync-types`):
   - `supabase gen types --local` → `packages/db/src/supabase/database.ts` (typed client, `Tables<'x'>`, `TablesInsert<'x'>`, `Enums<'x'>`).
   - `drizzle-kit pull` (reads the live database) → rebuilds Drizzle `schema.ts`/`relations.ts`.
   - `sed` cleanup fixes known bugs in that read-back, then Biome formats the output.
3. **Data migrations** (backfills that fill in or change existing rows) live in a separate `data-migrations/` folder. Never mix schema changes and data changes.

### Two ways to reach data, on purpose

- **Supabase client (close to raw SQL)** for simple queries, typed with the generated `Database` type: `type TypedSupabaseClient = SupabaseClient<Database>`.
- **Drizzle ORM** for transactions and complex queries.

Shared library code never *creates* clients. It takes a typed client passed in, so it works in any environment.

### Database connections on serverless: one cached Drizzle client

On Lambda and other serverless setups, keep the database client at module level, keyed by a hash of the connection string, with a tiny pool:

```ts
postgres(url, { max: 1, idle_timeout: 10, max_lifetime: 60 * 15 })
```

This stops the connection pool from running out as warm functions are reused. This one pattern saves real pain in production.

### Access rules in the database

Row-Level Security (RLS) policies check access inside the database, on top of the permission checks in the app's middleware. Two layers of defence.

---

## 6. Type-Safe API Layer (tRPC)

### Structure

```
packages/trpc/src/
├── routers/          # one file per domain (health.ts, firms.ts, ...)
└── server/
    ├── init.ts       # initTRPC + base procedures
    ├── context.ts    # context types
    └── middleware.ts # procedure builders (auth tiers)
```

### Layered procedure builders

Build a chain of procedures, each stricter than the last. Each router picks the right level and gets a fully typed context with more filled in:

```ts
publicProcedure        // tracing + audit middleware only
  → protectedProcedure // requires ctx.user, injects services
    → orgMemberProcedure / orgAdminProcedure  // .input(orgSchema).use(resolveMembership)
```

Techniques inside:

- `initTRPC.context<BaseContext>().create({ transformer: superjson, errorFormatter })`: the error formatter flattens Zod errors so clients get typed validation errors.
- The auth middleware **narrows the context type** (`user` can no longer be null) through `next<ProtectedContext>({ ctx: ... })`.
- One shared `resolveMembership()` helper backs every org-scoped procedure, so the access logic lives in exactly one place.
- **Faster type checks**: export explicit type aliases for procedure builders (`export type ProtectedProcedure = ...`) so tsc does not re-work deep generic chains on every use.
- Role rules for each procedure through `.meta({ requiredRoles: [...] })`, checked in middleware.
- Keep a written rule for what belongs in `ctx.services` (e.g., "external API + feature-agnostic + widely used") so the context does not become a junk drawer.

### Router pattern

```ts
export const thingsRouter = router({
  list: orgMemberProcedure
    .input(z.object({ ... }))
    .query(async ({ ctx, input }) => { ... }),
  create: orgAdminProcedure
    .input(createThingSchema)
    .mutation(async ({ ctx, input }) => {
      // bind Zod output to generated DB types at compile time:
      const row = input satisfies TablesInsert<'things'>
    }),
})
```

### One router, used three ways

Combine the same routers three ways: a router served from Lambda, a server-side caller for React Server Components, and an `AppRouter` type export for the browser client. Same code, three uses.

---

## 7. Frontend (Next.js App Router + TanStack Query)

### Server components first

- Server Components by default; `'use client'` only for parts the user interacts with.
- Route groups organise the app: `(auth)`, `(protected)`, `(misc)`; dynamic segments for each customer organisation (`(protected)/[orgSlug]/...`).
- A path alias (`#/` or `@/`) for imports from the app root.

### The tRPC + React Query setup (three-file convention)

- **`lib/trpc/server.tsx`**: starts with `import 'server-only'` (the build fails if it leaks to the client). Provides a direct server-side caller (`createCaller`), `getQueryClient = cache(makeQueryClient)` (one QueryClient per request through React `cache()`), and `prefetch()` + `<HydrateClient>` helpers. Server pages fetch queries ahead of time; client components pick up that data without fetching it again.
- **`lib/trpc/client.tsx`**: `'use client'`; `createTRPCContext<AppRouter>()` → a `useTRPC` hook. Client links: `splitLink` for request batching that can be switched off (`httpBatchLink` with `maxItems`, skipped with `op.context.skipBatch`), an auth header added from the session, `loggerLink` in dev, and an error link that sends failures to Sentry.
- **`lib/trpc/query-client.ts`**: `makeQueryClient()` with a default `staleTime` (e.g. 60s), superjson to pack data for server rendering, and `shouldDehydrateQuery` extended to include pending queries (so prefetched data can stream in).

Usage in components:

```ts
const { data, isPending, error } = useQuery(trpc.things.list.queryOptions({ ... }))
```

### Browser state: Zustand

Small stores in `lib/stores/*.ts` using `create<T>()(persist(..., { name, partialize }))`, saving only a chosen part of the state. React Query owns data from the server; Zustand owns pure UI state. Do not mix them.

### Environments

A shared `ENVIRONMENTS` constant (`['production','staging','demo','sandbox'] as const`) lives in the core package. Frontend environment detection, SST stage checks and CLI scripts all reuse it, so one place says which environments exist. Show a visible environment badge in every UI that is not production.

### Provider stack

Set up providers once in the root layout: Analytics → Theme → Tooltip → tRPC/Query → Auth. Import the design system's `globals.css` from the UI package.

---

## 8. Design System Package

- **shadcn/ui-style primitives** in `src/primitives/` (components you copy in and own, rather than closed libraries, with Radix UI underneath), larger app-level components in `src/design-system/`, plus `src/hooks/` and `src/lib/`.
- `components.json` points the shadcn CLI at your primitives folder so `npx shadcn add` keeps working.
- The `cn` helper everywhere: `const cn = (...i: ClassValue[]) => twMerge(clsx(i))`.
- `class-variance-authority` (cva) for component variant APIs.
- **Tailwind v4, CSS-first**: no `tailwind.config.js`; `@import "tailwindcss"`, `@plugin`, `@custom-variant dark`, theme tokens as CSS variables (oklch). Put `@source "../../apps/app/**/*.{ts,tsx}"` in the package's globals.css so the files that use it are scanned for class names.
- Always check the design system for an existing component before building a new one.

---

## 9. Serverless Backend (SST v3 on AWS)

### Infrastructure as typed code

Everything in one `sst.config.ts`:

- **Environments as code**: the `ENVIRONMENTS` const drives typed records (`API_URLS satisfies Record<Environment, string>`), the map from branch to stage for auto-deploy (`main` → production, `staging` → staging...), and `protected: ENVIRONMENTS.includes(stage)` with `removal: 'retain'` so real stages cannot be torn down by accident.
- **Secrets** as grouped `sst.Secret` objects, linked to functions by spreading: `link: [...Object.values(secrets.db)]`.
- **Transform helpers**: one `addSourcemapConfig(args)` function applied to every Lambda (Sentry release from `git rev-parse HEAD`, esbuild `sourcemap: 'linked'`), including gateway routes through `transform.route.handler`. Set it up once, apply it everywhere.
- **Queues** for background work: `new sst.aws.Queue(...)` + `.subscribe(handler)` with explicit `visibilityTimeout`, `timeout`, `memory`.
- **Crons** (scheduled jobs): `new sst.aws.Cron('Name', { schedule: 'cron(...)', function: {...} })`.

### Lambda handler wrappers

A `wrapHandler(handler, { schema })` factory for each trigger type (api-gateway / cron / webhook) keeps these in one place:

- `context.callbackWaitsForEmptyEventLoop = false`
- Zod checks on the incoming event
- Restoring the Sentry trace from `sentry-trace`/`baggage` headers, and `Sentry.withMonitor()` check-ins for crons
- The same error capture everywhere

Handlers then hold only business logic.

### tRPC on Lambda: useful extras

- **Give each path only what it needs**: attach only the queue URLs and secrets a given procedure path actually uses, so each call has the least access possible.
- Gzip responses over 1KB; alert when payloads get close to the 6MB Lambda response limit.
- `onError`: wrap unknown errors and keep their `cause`; log expected codes (`BAD_REQUEST`, `FORBIDDEN`) to Sentry at info level only.

---

## 10. Testing

- **Bun's built-in test runner**, no Jest. Test files: `*.test.ts` / `*.spec.ts`, placed next to the source.
- Global setup through `bunfig.toml` `[test] preload`, shipped from the shared config package: force `TZ=UTC`, and register happy-dom + testing-library matchers for UI packages.
- Focus tests on **utility functions and key business logic** (financial calculations, parsers). The main quality checks are `typecheck` + `lint`; do not chase test coverage on glue code.

```ts
import { describe, expect, test } from 'bun:test'

describe('computeIrr', () => {
  test.each([
    [input1, expected1],
    [input2, expected2],
  ])('handles %p', (input, expected) => {
    expect(computeIrr(input)).toBe(expected)
  })
})
```

---

## 11. Errors and Monitoring

- **Always chain `cause`**: `throw new Error(\`loading things: ${e.message}\`, { cause: e })`. This keeps the original stack and details for Sentry.
- At the API edge, throw `TRPCError({ code, message, cause })`; a global `onError` wraps anything else as `INTERNAL_SERVER_ERROR`, keeping the original as `cause`.
- Side effects that are not critical (audit logs, telemetry) go in a try/catch that logs but never fails the request.
- **Trace each request end to end**: pass Sentry trace headers from browser → RSC → Lambda so one trace covers the whole request.

---

## 12. Operations Scripts (the `apps/cli` pattern)

Save operations work as scripts that can be reviewed, instead of typing one-off commands:

- **`bash/`** for environment setup. Every script starts with `ROOT_DIR=$(git rev-parse --show-toplevel)` so it works from any folder. Examples worth copying:
  - `clean_deps.sh`: delete `node_modules/.turbo/.next/dist` across all workspaces.
  - `update_deps.sh`: `bun update` each workspace, then install at the root.
  - `refresh_aws_creds.sh`: `aws sso login`, pull the keys out of the CLI cache with `jq`, write `~/.aws/credentials` (backing up the old file first).
  - Database dump/reset scripts that take the environment as a setting.
- **`bun/`** for one-off TypeScript scripts (migrations, bulk emails, integration backfills), grouped by area and run directly with `bun run`. They reuse the same shared packages (`@yourorg/db`, `@yourorg/lib`) as the apps, use `commander` for command-line arguments and `chalk` for output, and have `.spec.ts` tests next to shared helpers.
- Add the common ones to the root `package.json` scripts so people can find them (`bun run clean-deps`).

---

## 13. Docs for AI Coding Tools

Keep a `CLAUDE.md` (and/or `AGENTS.md`) at the repo root covering: ideas, commands, a map of the architecture, code style, common patterns with short code examples, environment setup, and limits. This makes AI coding assistants much more effective and also works as onboarding docs for people. Keep it up to date as conventions change.

---

## 14. Using These Standards Outside TypeScript

Most of this guide is not really about TypeScript. It is about **ways to enforce rules automatically**. The parts that carry over, most important first:

1. **Version control from day one.** Nothing else can be enforced without it (hooks, CI and reviews all depend on git).
2. **One manifest + one lockfile.** Declare dependencies and tool config in one main file (`package.json` → `pyproject.toml` / `go.mod` / `Cargo.toml`).
3. **One fast tool per job (format, lint, typecheck, test, dead code)**, each run with one command, with its config saved in the repo.
4. **The same task names in every project** (`fmt`, `lint`, `typecheck`, `test`, `dev`), behind a task runner that works for any language (`Makefile`, `justfile`, or `mise` tasks), so habits and CI are the same whether the repo is TS, Python or Rust.
5. **Enforce by machine, not by asking people**: pre-commit hooks (lefthook works with any language) for formatting, CI for typecheck + lint + test. A convention that is not a failing check will drift.
6. **Architecture as lint rules**: in any language, put layer rules ("core imports nothing from apps") in an import-linter, not a wiki page.
7. **Types generated from the source of truth** (database schema, API spec) instead of hand-kept copies.
8. **Saved operations scripts** instead of one-off shell history.
9. **A `CLAUDE.md`/`AGENTS.md`** that records ideas, commands and patterns.

### Matching tools by language

| Job | TypeScript (this guide) | Python | Go | Rust |
|---|---|---|---|---|
| Package/env manager | Bun | **uv** | go mod | cargo |
| Format + lint | Biome | **ruff** (`ruff format` + `ruff check`) | gofmt + golangci-lint | rustfmt + clippy |
| Type checking | tsc / tsgo | **pyright** or mypy (strict) | compiler | compiler |
| Tests | bun test | **pytest** | go test | cargo test |
| Dead code / unused deps | knip | ruff (F401/F841) + vulture, `uv` for deps | golangci-lint (unused) | clippy + cargo-udeps |
| Import/layer rules | Biome `noRestrictedImports` | **import-linter** or ruff `TID` (banned-api/relative rules) | depguard (golangci-lint) | cargo workspaces + visibility |
| Git hooks | lefthook | lefthook or pre-commit | lefthook | lefthook |
| Task runner | turbo + package scripts | **just / Makefile** (or uv scripts) | Makefile | cargo aliases / just |
| Version pinning | packageManager field + bun.lock | `uv.lock` + `requires-python` | go.mod | Cargo.lock |

### Small Python kit for enforcing rules (~4 files)

```toml
# pyproject.toml
[project]
name = "myproject"
requires-python = ">=3.12"

[tool.ruff]
line-length = 100
[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "TID"]  # errors, imports, modernize, bugbear

[tool.pyright]
typeCheckingMode = "strict"

[tool.pytest.ini_options]
testpaths = ["tests"]
```

```yaml
# lefthook.yml — same tool as the TS repos
pre-commit:
  parallel: true
  commands:
    ruff:
      glob: "*.py"
      run: uv run ruff format {staged_files} && uv run ruff check --fix {staged_files}
      stage_fixed: true
```

```make
# Makefile — uniform verbs across all repos
fmt:        ; uv run ruff format .
lint:       ; uv run ruff check .
typecheck:  ; uv run pyright
test:       ; uv run pytest
check: fmt lint typecheck test
```

Plus one CI workflow that runs `make check`. Direct matches: ruff's import rules ≈ Biome `noRestrictedImports`; `uv.lock` ≈ `bun.lock`; pyright strict ≈ `strict: true` tsconfig; import-linter contracts ≈ the package dependency graph in §4.

### Sharing standards across many repos

- Keep a **standards repo** (or this doc + a template repo per language) that holds the main `ruff`/`biome`/`lefthook`/CI configs. New projects copy it or start from its template (the `turbo gen workspace --copy` idea, made general: `copier`/`cookiecutter` for Python).
- Where tools allow it, configs can be *inherited* instead of copied: `extends` in Biome/tsconfig, `[tool.ruff] extend = "../ruff-base.toml"`, shared reusable CI workflows (`uses: org/standards/.github/workflows/check.yml`).
- Because every repo has the same `make check`, one CI workflow for the whole organisation can check every repo, whatever its language.

---

## Quick-Start Checklist for a New Project

1. `bun init` a workspace monorepo: `apps/*`, `packages/*`; pin `packageManager`.
2. Add Turborepo with `build`/`dev`/`lint`/`typecheck`/`test` tasks and a `globalEnv` allowlist.
3. Add Biome (format + lint + import sorting + file-name rule), lefthook pre-commit, knip, syncpack.
4. Create `packages/typescript-config` with a strict `base.json` + variants + shared test setup.
5. Create `packages/lib` (domain logic) and `packages/ui` (cn + cva + Tailwind v4 + shadcn primitives), with subpath exports that point at source.
6. Enforce the package dependency graph with Biome `noRestrictedImports` overrides.
7. Set up the database with SQL migrations + generated types (`supabase gen types` / `drizzle-kit pull`) and a `sync-types` script.
8. Build the API in tRPC with layered procedure builders (public → logged in → scoped) and superjson.
9. Wire the Next.js App Router with the server/client/query-client tRPC trio; prefetch on the server, then hydrate.
10. Define infrastructure in SST with environments-as-code, secrets and handler wrappers.
11. Add an `apps/cli` for saved operations scripts.
12. Write the `CLAUDE.md`.

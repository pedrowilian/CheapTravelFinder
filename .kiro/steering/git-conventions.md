# Git Conventions

These conventions apply to all commits and branches in the CheapTravelFinder project.

## Conventional Commits

All commit messages must follow the [Conventional Commits](https://www.conventionalcommits.org/) specification.

### Format

```
<type>(<optional scope>): <description>

[optional body]

[optional footer(s)]
```

### Commit Types

| Type | When to Use |
|---|---|
| `feat` | A new feature or user-facing functionality |
| `fix` | A bug fix |
| `docs` | Documentation changes (README, docstrings, comments) |
| `test` | Adding or updating tests (no production code changes) |
| `chore` | Maintenance tasks (dependency updates, config changes, CI tweaks) |
| `refactor` | Code restructuring with no behavior change |
| `ci` | CI/CD pipeline changes (GitHub Actions, workflows) |
| `style` | Formatting changes (whitespace, semicolons, ruff fixes) with no logic change |

### Rules

- The description must be lowercase and not end with a period.
- Keep the subject line under 72 characters.
- Use the imperative mood: "add feature" not "added feature" or "adds feature".
- Separate subject from body with a blank line if a body is included.
- Use the body to explain *what* and *why*, not *how*.
- Reference issue numbers in the footer when applicable: `Closes #42`.

### Scope (Optional)

Use a scope to indicate the area of the codebase affected:

- `scraper` — Scraper modules (Avianca, Copa, base, registry)
- `store` — Price store and data persistence
- `config` — Configuration manager and environment loading
- `reporter` — Trend reporter
- `scheduler` — Scheduling logic
- `cli` — CLI commands
- `models` — Data models
- `deps` — Dependency changes

### Examples

```
feat(scraper): add Copa Airlines scraper module
fix(store): handle corrupted JSONL lines without crashing
docs: update README with setup instructions
test(reporter): add property test for trend direction computation
chore(deps): bump playwright to 1.49.1
refactor(config): extract IATA validation into shared utility
ci: add ruff lint check to GitHub Actions workflow
style: apply ruff formatting to all source files
```

### Breaking Changes

- Add `!` after the type/scope for breaking changes: `feat(config)!: change config format to YAML`.
- Include a `BREAKING CHANGE:` footer explaining the migration path.

## Branch Naming

- Feature branches: `feat/<short-description>` (e.g., `feat/cheap-flight-finder`).
- Bug fix branches: `fix/<short-description>`.
- Never push directly to `main` or `master`.

## Commit Hygiene

- Make small, focused commits. Each commit should represent one logical change.
- Do not mix formatting changes with logic changes in the same commit.
- Stage specific files rather than using `git add .` to avoid committing unrelated changes.
- Verify `.gitignore` excludes `.env`, `data/`, `logs/`, and cache directories before committing.

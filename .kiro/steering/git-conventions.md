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

## Semantic Versioning

This project follows [Semantic Versioning 2.0.0](https://semver.org/) (`MAJOR.MINOR.PATCH`).

### Version Format

- **MAJOR** (`X.0.0`): Breaking changes that require migration (config format changes, removed features).
- **MINOR** (`0.X.0`): New features that are backward-compatible (new scraper, new CLI command, new config option).
- **PATCH** (`0.0.X`): Bug fixes and minor improvements that don't change the API.

### Version Bump Rules

| Commit Type | Version Bump | Example |
|---|---|---|
| `feat` | MINOR | `0.1.0` → `0.2.0` |
| `feat!` (breaking) | MAJOR | `0.2.0` → `1.0.0` |
| `fix` | PATCH | `0.2.0` → `0.2.1` |
| `docs`, `test`, `ci`, `style`, `chore`, `refactor` | No bump (or PATCH if released) | — |

### Git Tags

- Every release gets a Git tag in the format `vMAJOR.MINOR.PATCH` (e.g., `v0.1.0`, `v1.0.0`).
- Tags are annotated: `git tag -a v0.2.0 -m "feat: add email notifications and SerpApi integration"`.
- Tags are pushed to remote: `git push origin v0.2.0`.
- Never delete or move published tags.

### Release Process

1. Merge feature/fix branch to `main` via PR.
2. Update the version in `pyproject.toml` (`version = "X.Y.Z"`).
3. Commit: `chore: bump version to vX.Y.Z`.
4. Create annotated tag: `git tag -a vX.Y.Z -m "description"`.
5. Push tag: `git push origin vX.Y.Z`.
6. GitHub Actions automatically creates a GitHub Release with changelog.

### Changelog

- The GitHub Release workflow auto-generates a changelog from conventional commits between tags.
- Each release note groups changes by type: Features, Bug Fixes, Documentation, etc.

### Pre-release Versions

- Use `-alpha`, `-beta`, `-rc` suffixes for pre-releases: `v1.0.0-alpha.1`.
- Pre-releases are not promoted to latest on GitHub.

// commitlint configuration for Conventional Commits
// Install: npm install --save-dev @commitlint/cli @commitlint/config-conventional
// Usage:  echo "feat: add feature" | npx commitlint
// CI:     npx commitlint --from=HEAD~1

module.exports = {
  extends: ["@commitlint/config-conventional"],
  rules: {
    // Enforce allowed commit types
    "type-enum": [
      2,
      "always",
      ["feat", "fix", "docs", "test", "chore", "refactor", "ci", "style"],
    ],
    // Type must be lowercase
    "type-case": [2, "always", "lower-case"],
    // Type is required
    "type-empty": [2, "never"],
    // Subject is required
    "subject-empty": [2, "never"],
    // Subject must be lowercase
    "subject-case": [2, "always", ["lower-case", "sentence-case"]],
    // No period at end of subject
    "subject-full-stop": [2, "never", "."],
    // Max subject length
    "header-max-length": [2, "always", 72],
    // Blank line between header and body
    "body-leading-blank": [1, "always"],
    // Blank line between body and footer
    "footer-leading-blank": [1, "always"],
    // Allowed scopes (optional, but validated when present)
    "scope-enum": [
      1,
      "always",
      [
        "scraper",
        "store",
        "config",
        "reporter",
        "scheduler",
        "cli",
        "models",
        "deps",
      ],
    ],
    // Scope must be lowercase
    "scope-case": [2, "always", "lower-case"],
  },
};

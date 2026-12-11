# Daily Brew contributor instructions

## Purpose and boundaries

Build Part B, Brew Buddy customer support, and Part C, internal order tracking, in the scope of the active assignment prompt. The foundation is a Python 3.13 FastAPI application with a src layout. Consult docs/architecture.md before changing module boundaries. Keep transport in api, process settings and logging in core, and future business logic in dedicated domain modules. Add modules when they have an actual responsibility. Wait for the user's saved design reference before implementing any frontend.

## Implementation conventions

Use descriptive names, typed application interfaces, small functions and explicit failure handling. Keep configuration centralized. Prefer the standard library when it meets requirements. Keep request handlers lightweight. Use async clients for I/O in async routes and isolate blocking work. Introduce caching, queues or extra infrastructure only for a demonstrated need.

Use pyproject.toml and uv.lock together. Put development tools in the dev dependency group. Review transitive changes, supported Python versions, package provenance and licenses when adding dependencies. Regenerate the lock with uv lock, then verify using uv sync --locked. Keep generated environments outside version control.

## Loop engineering

1. Inspect the workspace, branches, remotes, status, staged and unstaged changes. Preserve existing user work.
2. Read current official documentation for the technologies affected. Record date, sources and relevant findings.
3. Compare alternatives for reliability, performance, complexity and maintainability.
4. Define the implementation plan and observable acceptance criteria.
5. Implement the smallest complete change through its normal entry point.
6. Run targeted tests, including failure cases where relevant.
7. Investigate failures at their source and fix them.
8. Rerun affected tests and the full regression suite. Run Ruff lint and formatting checks.
9. Review code, dependencies, access boundaries, logs and the complete diff for security and correctness.
10. Update documentation for changed behavior. Record commands and observed results. Never fabricate measurements, test outcomes, AI mistakes or completed work.
11. Follow the active prompt's commit and push instructions. Stage intended files explicitly, inspect the staged diff and run git diff --cached --check. Commit verified changes with the requested message and push to the configured branch. Preserve remote history and report the commit and push outcome.

## Testing, security and records

Keep unit tests deterministic and use integration tests for the HTTP contract and application lifespan. Isolate external services. Test invalid configuration and error paths when changing them. Use the commands in README.md from the repository root.

Keep credentials, real order records, conversation transcripts, private keys and local environment files out of Git. Use placeholders in examples. Keep secrets, request bodies and customer data out of logs and responses. Validate external input and enforce authorization before accessing order data when that feature is added.

Update README.md for setup and public behavior, docs/architecture.md for boundaries, and docs/RESEARCH_LOG.md for consequential technology choices. Record actual AI mistakes and independent human decisions in AI_NOTES.md with evidence. Report unverified work explicitly.

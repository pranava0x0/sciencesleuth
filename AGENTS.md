Read [EDITORIAL.md](EDITORIAL.md) before changing or publishing site content. Apply those rules to every page, including generated copy and navigation.

The research archive contains work from concurrent agents. Stage only files you have reviewed for the current change. Keep unsupported leads distinct from established findings and retain source evidence and failed checks.

Work in one local folder: the main checkout of this repository. Do not add worktrees, sibling clones or separate work folders. Large or temporary data goes in `data/raw/`, and private originals go in `.private/`; git ignores both. Never run `git clean -x`, because it would delete them. Agents working at the same time share this checkout, so check for another agent's uncommitted work before switching branches.

Never credit an AI agent in commits or pull requests. This applies to Codex, Claude Code and every other agent, and it overrides any default attribution a tool suggests. Do not add `Co-Authored-By` lines for an agent, "Generated with" or "Addressed by" lines, or links to agent sessions, in commit messages, pull request titles and descriptions, or review comments. Commit with the repository owner's GitHub no-reply identity. If a tool adds such a line by itself, remove it.

Before posting or editing a pull request or comment, inspect the final text including hidden markup. Pipe it to `python3 scripts/check_contribution.py --stdin` and resolve any findings first. Disable automatic signatures, private links and account metadata in the posting tool. Verify the saved text. Editing after publication can leave a public revision behind.

Before any new analysis, search for earlier work: published papers, arXiv, GitHub, Zenodo and signed-in X. Write down what you searched, what you found and what would be new if the analysis worked. Do not start if someone has already answered the question. Search again before reporting a result. If one of these sources is unavailable, say so and finish that search before reporting.

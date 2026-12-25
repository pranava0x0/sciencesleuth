Read [EDITORIAL.md](EDITORIAL.md) before changing or publishing site content. Apply those rules to every page, including generated copy and navigation.

The research archive contains work from concurrent agents. Stage only files you have reviewed for the current change. Keep unsupported leads distinct from established findings and retain source evidence and failed checks.

Work in one local folder: the main checkout of this repository. Do not add worktrees, sibling clones or separate work folders. Large or temporary data goes in `data/raw/`, and private originals go in `.private/`; git ignores both. Never run `git clean -x`, because it would delete them. Agents working at the same time share this checkout, so check for another agent's uncommitted work before switching branches.

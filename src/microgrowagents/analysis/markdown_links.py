"""Resolve relative markdown link targets, and report the ones that do not exist.

Nothing in this repository checked link targets until 2026-07-31, when a 42-file document
move broke eight of them and passed every gate — `just test`, the phrasing gate, the pinned
figure gate, the provenance verifier and the frozen-baseline check. The move rewrote link
LABELS and left the TARGETS, so the rendered text named the right file and the link went
nowhere; nothing reads rendered markdown, so nothing noticed.

Scope is deliberately narrow, because a link checker that reports things a human then has to
dismiss is one that gets switched off:

- **Relative targets only.** `http(s):`, `mailto:` and other schemes are somebody else's
  uptime, not a fact about this tree.
- **An anchor must work wherever the page is read** (#2325). GitHub and the built site derive a
  heading's anchor by different rules: `Agents & Skills` is `#agents--skills` on GitHub and
  `#agents-skills` on the site. `check_file` stops at the file. `check_anchors` checks the
  fragment by GitHub's rule, since every tracked page is read there. The site's rule is left to
  mkdocs, which `just check-docs` runs on the pages the site publishes. A heading under `docs/`
  that the two disagree on has to be reworded before it can be linked.
- **Gitignored targets are legitimate.** `data/`, `outputs/` and the downloaded reference
  PDFs are local-only by policy, so a link into them is correct-but-absent on a fresh
  clone. Whether a path is local-only is decided by **asking git**, not by a prefix list:
  the first version hardcoded `("data/", "outputs/")` and missed
  `docs/references/papers/*.pdf`, so `STATUS.md` passed locally and failed in CI. A gate
  whose verdict depends on which machine it runs on is not a gate.
"""

from __future__ import annotations

import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Callable
from urllib.parse import unquote

if TYPE_CHECKING:
    from markdown_it.token import Token

#: Inline links and images: `[label](target)` / `![label](target)`. Reference-style
#: definitions are matched separately below.
_INLINE = re.compile(r"!?\[[^\]]*\]\(\s*([^)\s]+?)(?:\s+\"[^\"]*\")?\s*\)")

#: Reference definitions at the start of a line: `[label]: target`.
_REFDEF = re.compile(r"^\[[^\]]+\]:\s*(\S+)", re.MULTILINE)

#: Fenced code blocks — link-looking text inside them is illustrative, not a link.
_FENCE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)

_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

#: An explicit anchor: an `id` on any tag, or the older `name`.
_HTML_ANCHOR = re.compile(r"""<[a-zA-Z][^>]*?\s(?:id|name)\s*=\s*["']([^"']+)["']""")


def git_toplevel_problem(repo: Path) -> str | None:
    """Why `repo` is not the top level of a Git checkout, or None when it is (#1867).

    Git's own message is passed on when it finds no repository or refuses one, for example
    as of dubious ownership. A directory inside another checkout is refused too: it must not
    borrow that checkout's index or ignore rules. The comparison asks the filesystem, so a
    differently cased path to the same directory on macOS still matches.
    """
    try:
        top = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True)
    except OSError as exc:
        return f"Git could not be run: {exc}"
    if top.returncode != 0:
        return top.stderr.strip() or f"git rev-parse exited with status {top.returncode}"
    toplevel = top.stdout.strip()
    try:
        if os.path.samefile(toplevel, repo):
            return None
    except OSError as exc:
        return f"its Git top level, {toplevel}, could not be compared with it: {exc}"
    return f"it lies inside another Git checkout, {toplevel}"


@lru_cache(maxsize=None)
def git_ignores(repo: Path, rel: str) -> bool:
    """Whether a **tracked** `.gitignore` in `repo` ignores `rel`.

    Works on paths that do not exist — `check-ignore` matches patterns, not the tree —
    which is the case that matters here. The requested root must be the Git top-level;
    a directory nested in another checkout must not inherit its ancestor's ignore rules.

    **Only tracked `.gitignore` files count.** `git check-ignore` also consults
    `.git/info/exclude` and the user's `core.excludesFile`, both of which are per-machine.
    Honouring those would reintroduce the exact defect this function was written to remove:
    a link passing locally because of one developer's global ignore list and failing in CI.
    Demonstrated — with a `core.excludesFile` containing `README.md`, a missing
    `nowhere/README.md` flips from reported to silently skipped.

    So we inspect the source and pattern of the match, require a tracked `.gitignore`
    inside this root, and reject negated patterns. `core.excludesFile` is neutralised so
    a global list cannot even produce a match to inspect.
    """
    root = repo.resolve()
    try:
        if git_toplevel_problem(root) is not None:
            return False
        # Evaluate tracked rules even when local overrides made Git report no match
        # or exposed another tracked child rule. The local winner is not authoritative.
        return _tracked_policy_ignores(root, rel)
    except (OSError, subprocess.SubprocessError):
        return False


def _tracked_policy_ignores(root: Path, rel: str) -> bool:
    """Ask Git using only tracked ignore rules and the real read-only index (#1078)."""
    git_dir = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--absolute-git-dir"],
        check=True, capture_output=True, text=True).stdout.strip()
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.gitignore"],
        check=True, capture_output=True, text=True).stdout.split("\0")
    # Keep Git's real index so a missing tracked target is never treated as ignored.
    # Only ignore files are copied; the repository and its index are read-only here.
    with TemporaryDirectory(prefix="mga-tracked-ignore-") as directory:
        projection = Path(directory).resolve()
        copied = set()
        for relative in tracked:
            source = root / relative
            if Path(relative).name != ".gitignore" or source.is_symlink() or not source.is_file():
                continue
            destination = projection / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
            copied.add(relative)
        proc = subprocess.run(
            ["git", "--git-dir", git_dir, "--work-tree", str(projection), "-C", str(projection),
             "-c", "core.excludesFile=", "check-ignore", "-v", "-z", "--stdin"],
            input=rel + "\0", capture_output=True, text=True)
        fields = proc.stdout.split("\0")
        if proc.returncode != 0 or len(fields) < 4 or Path(fields[0]).name != ".gitignore":
            return False
        source = (projection / fields[0]).resolve()
        return (source.is_relative_to(projection)
                and source.relative_to(projection).as_posix() in copied
                and not fields[2].startswith("!"))


@dataclass(frozen=True)
class BrokenLink:
    source: Path
    target: str
    resolved: Path

    def render(self) -> str:
        return f"{self.source}\n    links to : {self.target}\n    resolves : {self.resolved}"


def extract_targets(text: str) -> list[str]:
    """Link targets in `text`, excluding fenced code.

    >>> extract_targets("see [x](a/b.md) and [y](https://e.com)")
    ['a/b.md', 'https://e.com']
    >>> extract_targets("```\\n[not a link](nope.md)\\n```\\n[real](yes.md)")
    ['yes.md']
    """
    stripped = _FENCE.sub("", text)
    return _INLINE.findall(stripped) + _REFDEF.findall(stripped)


def is_checkable(target: str) -> bool:
    """Whether `target` names something in this tree that we can resolve.

    >>> is_checkable("docs/x.md"), is_checkable("https://e.com")
    (True, False)
    >>> is_checkable("#a-heading"), is_checkable("mailto:a@b.c")
    (False, False)
    """
    return bool(target) and not target.startswith("#") and not _SCHEME.match(target)


def _parse(text: str) -> list[Token]:
    """`text` as CommonMark tokens; the parser is imported here because only the checker needs it."""
    from markdown_it import MarkdownIt

    return MarkdownIt("commonmark").enable("table").parse(text)


def _github_slug(heading: str) -> str:
    """GitHub's rule: keep letters, marks, digits, `_`, `-` and spaces, then turn each space into `-`."""
    kept = (c for c in heading.strip().lower() if c in "- " or unicodedata.category(c)[0] in "LM"
            or unicodedata.category(c) in ("Nd", "Pc"))
    return "".join(kept).replace(" ", "-")


def page_anchors(text: str) -> set[str]:
    """The anchors GitHub gives a Markdown page: its headings and its explicit HTML ids.

    A YAML header reads as an underlined heading here and as a table on GitHub. That only adds
    an anchor made of the whole header, which nobody links to.

    >>> page_anchors("## Agents & Skills")
    {'agents--skills'}
    """
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    tokens = _parse(text)
    for token, following in zip(tokens, [*tokens[1:], None]):
        if token.type == "heading_open" and following is not None:
            words = "".join(part.content for part in following.children or []
                            if part.type in ("text", "code_inline"))
            slug = _github_slug(words)
            repeat = seen.get(slug, 0)
            seen[slug] = repeat + 1
            anchors.add(f"{slug}-{repeat}" if repeat else slug)
        for part in [token, *(token.children or [])]:
            if part.type in ("html_block", "html_inline"):
                anchors.update(_HTML_ANCHOR.findall(part.content))
    return anchors


@dataclass(frozen=True)
class BrokenAnchor:
    source: Path
    target: str
    page: Path

    def render(self) -> str:
        return f"{self.source}\n    links to : {self.target}\n    GitHub gives no such anchor in {self.page}"


def check_anchors(path: Path, repo: Path,
                  is_ignored: Callable[[str], bool] | None = None) -> list[BrokenAnchor]:
    """Links in `path` whose fragment is not an anchor GitHub gives the page they name.

    A page that is missing, outside `repo` or not Markdown is left to `check_file`. A
    gitignored page is not judged, since it exists on some machines only.
    """
    root = repo.resolve()
    ignored = is_ignored if is_ignored is not None else (lambda r: git_ignores(root, r))
    links = [str(part.attrs["href"]) for token in _parse(path.read_text(encoding="utf-8"))
             for part in token.children or [] if part.type == "link_open"]
    anchors: dict[Path, set[str]] = {}
    out: list[BrokenAnchor] = []
    for target in links:
        name, _, fragment = (unquote(part) for part in target.partition("#"))
        if _SCHEME.match(target) or fragment in ("", "top"):  # browsers need no anchor for `#top`
            continue
        page = (_link_base(path, root) / name).resolve() if name else path.resolve()
        if name and not (page.suffix == ".md" and page.is_relative_to(root) and page.is_file()):
            continue
        if page not in anchors:
            anchors[page] = page_anchors(page.read_text(encoding="utf-8"))
        if fragment not in anchors[page] and not (name and ignored(page.relative_to(root).as_posix())):
            out.append(BrokenAnchor(path, target, page))
    return out


def _link_base(path: Path, root: Path) -> Path:
    """The directory `path`'s relative links start from: a symlink's target's, when that is in `root`."""
    target_file = path.resolve()
    return target_file.parent if target_file.is_relative_to(root) else path.parent.resolve()


def check_file(path: Path, repo: Path,
               is_ignored: Callable[[str], bool] | None = None) -> list[BrokenLink]:
    """Relative links in `path` whose targets neither exist nor are gitignored.

    Symlinked Markdown files whose target lies inside `repo` resolve relative links from
    the target's directory while keeping `path` as `BrokenLink.source`.

    `is_ignored` takes a repo-relative POSIX path and defaults to asking git. Injectable
    so tests can state the policy directly instead of constructing a git repository.
    """
    root = repo.resolve()
    base = _link_base(path, root)
    ignored = is_ignored if is_ignored is not None else (lambda r: git_ignores(root, r))
    out: list[BrokenLink] = []
    for target in extract_targets(path.read_text()):
        if not is_checkable(target):
            continue
        clean = target.split("#", 1)[0]
        if not clean:
            continue  # pure anchor after splitting, e.g. "#top"
        resolved = (base / clean).resolve()
        try:
            rel = resolved.relative_to(root).as_posix()
        except ValueError:
            # Escaped the repository entirely — always wrong, and the usual symptom of a
            # `../` that was correct one directory level ago.
            out.append(BrokenLink(path, target, resolved))
            continue
        if resolved.exists():
            continue
        if ignored(rel):
            continue  # local-only by policy; absent on a fresh clone is expected
        out.append(BrokenLink(path, target, resolved))
    return out

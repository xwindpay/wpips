#!/usr/bin/env python3
"""Check the format of the WPIPs in this repository.

    python scripts/check_wpips.py                  check files, headers, sections, the README table and local links
    python scripts/check_wpips.py --links          also check links to other sites
    python scripts/check_wpips.py --write-table    update the table in README.md
    python scripts/check_wpips.py --base <commit>  also check that new numbers were assigned by an editor

Environment:
    NUMBER_ASSIGNED=true   the pull request has the "number-assigned" label
    REPO_PRIVATE=true      the repository is private, so its own web pages cannot be checked

The script uses only the Python standard library. The rules come from WPIP-1.
"""

import argparse
import concurrent.futures
import datetime
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TYPES = ["Consensus", "Networking", "Interface", "Application", "Process", "Informational"]
STATUSES = ["Draft", "Review", "Accepted", "Active", "Rejected", "Withdrawn", "Replaced"]
SECTIONS = [
    "Abstract",
    "Motivation",
    "Specification",
    "Rationale",
    "Backwards Compatibility",
    "Security Considerations",
    "Test Cases",
    "Reference Implementation",
    "Copyright",
]
REQUIRED = ["WPIP", "Title", "Authors", "Status", "Type", "Assigned", "License"]
OPTIONAL = ["Discussion", "Activation", "Requires", "Replaces", "Replaced-By"]
LICENSE = "CC0-1.0"
MAX_TITLE = 60
# WPIP-1 created the process, so it could not have a discussion under that process.
NO_DISCUSSION = {1}

REPO_URL = "https://github.com/xwindpay/wpips"
NUMBERED = re.compile(r"^wpip-(\d{4})\.md$")
UNNUMBERED = re.compile(r"^wpip-draft-[a-z0-9]+(-[a-z0-9]+)*\.md$")
AUTHOR = re.compile(r"^[^,()@<>|]+ \(@[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})\)$")
ACTIVATION = re.compile(r"^(block [1-9]\d*|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)$")
TABLE_START = "<!-- wpip-table:start -->"
TABLE_END = "<!-- wpip-table:end -->"
FENCE = re.compile(r"^(```|~~~).*?^\1[ \t]*$", re.M | re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.notes = []

    def error(self, where, message):
        self.errors.append(f"{where}: {message}")

    def warn(self, where, message):
        self.warnings.append(f"{where}: {message}")


def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


# --- headers and sections -------------------------------------------------------------------------


def parse_header(text):
    """Return (fields, problems) from the first code block of a WPIP."""
    match = re.search(r"^```\n(.*?)^```", text, re.M | re.S)
    if not match or re.search(r"^## ", text[: match.start()], re.M):
        return None, ["the header code block is missing. It must come before the first section"]
    fields, problems = {}, []
    for line in match.group(1).splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not sep:
            problems.append(f'header line "{line.strip()}" is not in the form "Field: value"')
        elif key not in REQUIRED + OPTIONAL:
            problems.append(f'unknown header field "{key}"')
        elif key in fields:
            problems.append(f'header field "{key}" appears more than once')
        else:
            fields[key] = value
    return fields, problems


def sections(text):
    """Return {heading: body} for level-2 headings, ignoring code blocks and comments."""
    # Keep code block content as a marker, so a section that only holds code is not seen as empty.
    clean = FENCE.sub("[code]", COMMENT.sub("", text))
    parts = re.split(r"^## +(.+?) *$", clean, flags=re.M)
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts), 2)]


def valid_date(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def number_list(value):
    parts = [p.strip() for p in value.split(",")]
    return [int(p) for p in parts] if all(re.fullmatch(r"[1-9]\d*", p) for p in parts) else None


def check_document(path, report):
    """Check one WPIP file. Return its header fields, or None if there is no usable header."""
    name = path.name
    text = read(path)
    match = NUMBERED.match(name)
    number = int(match.group(1)) if match else None

    fields, problems = parse_header(text)
    for problem in problems:
        report.error(name, problem)
    if fields is None:
        return None

    for key in REQUIRED:
        if not fields.get(key):
            report.error(name, f'header field "{key}" is missing or empty')
    get = lambda key: fields.get(key, "")

    if number is None:
        if get("WPIP") not in ("", "?"):
            report.error(name, 'the author must not choose a number. Use "WPIP: ?" until an editor assigns one')
        if get("Assigned") not in ("", "?"):
            report.error(name, '"Assigned" must be "?" until an editor assigns a number')
        if get("Status") not in ("", "Draft"):
            report.error(name, "a proposal without a number must have the status Draft")
    else:
        if number == 0:
            report.error(name, "0 is not a valid WPIP number")
        if get("WPIP") and get("WPIP") != str(number):
            report.error(name, f'the header says "WPIP: {get("WPIP")}" but the file name says {number}')
        if get("Assigned") and not valid_date(get("Assigned")):
            report.error(name, '"Assigned" must be a real date in the form yyyy-mm-dd')

    title = get("Title")
    if len(title) > MAX_TITLE:
        report.error(name, f"the title has {len(title)} characters. The limit is {MAX_TITLE}")
    if "|" in title:
        report.error(name, 'the title must not contain "|"')
    heading = f"# WPIP-{number if number is not None else '?'}: {title}"
    if title and text.split("\n", 1)[0].rstrip() != heading:
        report.error(name, f'the first line must be "{heading}"')

    for author in filter(None, (a.strip() for a in get("Authors").split(","))):
        if not AUTHOR.match(author):
            report.error(name, f'author "{author}" must be in the form "Name (@github-name)"')
    if get("Type") and get("Type") not in TYPES:
        report.error(name, f'type "{get("Type")}" is not valid. Use one of: {", ".join(TYPES)}')
    if get("Status") and get("Status") not in STATUSES:
        report.error(name, f'status "{get("Status")}" is not valid. Use one of: {", ".join(STATUSES)}')
    if get("License") and get("License") != LICENSE:
        report.error(name, f"the license must be {LICENSE}")

    if number not in NO_DISCUSSION and not re.match(re.escape(REPO_URL) + r"/discussions/\d+$", get("Discussion")):
        report.error(name, f'"Discussion" must link to a discussion, such as {REPO_URL}/discussions/<number>')

    if get("Type") == "Consensus" and get("Status") in ("Accepted", "Active") and not get("Activation"):
        report.error(name, 'an Accepted or Active Consensus proposal needs "Activation"')
    if "Activation" in fields and not ACTIVATION.match(get("Activation")):
        report.error(name, '"Activation" must be "block <number>" or a UTC time such as 2030-01-31T00:00:00Z')

    if get("Status") == "Replaced" and not get("Replaced-By"):
        report.error(name, 'a Replaced proposal needs "Replaced-By"')
    if get("Replaced-By") and get("Status") != "Replaced":
        report.error(name, '"Replaced-By" is only allowed when the status is Replaced')
    for key in ("Requires", "Replaces", "Replaced-By"):
        if key in fields:
            numbers = number_list(fields[key])
            if numbers is None:
                report.error(name, f'"{key}" must be a list of WPIP numbers, such as "1, 2"')
                continue
            for n in numbers:
                if n == number:
                    report.error(name, f'"{key}" points to the proposal itself')
                elif not (path.parent / f"wpip-{n:04d}.md").is_file():
                    report.error(name, f'"{key}" points to WPIP-{n}, which does not exist')

    found = sections(text)
    names = [heading for heading, _ in found]
    for wanted in SECTIONS:
        if names.count(wanted) == 0:
            report.error(name, f'section "{wanted}" is missing')
        elif names.count(wanted) > 1:
            report.error(name, f'section "{wanted}" appears more than once')
        elif not dict(found)[wanted].strip():
            report.error(name, f'section "{wanted}" is empty. If it does not apply, say why')
    order = [n for n in names if n in SECTIONS]
    if sorted(order, key=SECTIONS.index) != order:
        report.error(name, "the sections are not in the order of the template")

    return fields if number is not None else None


# --- README table ---------------------------------------------------------------------------------


def build_table(documents):
    rows = ["| Number | Title | Authors | Type | Status |", "|---|---|---|---|---|"]
    for number, f in sorted(documents.items()):
        cells = [f"[{number}](wpip-{number:04d}.md)"] + [f.get(k, "") for k in ("Title", "Authors", "Type", "Status")]
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)


def check_table(root, documents, report, write):
    path = root / "README.md"
    text = read(path) if path.is_file() else ""
    if text.count(TABLE_START) != 1 or text.count(TABLE_END) != 1:
        report.error("README.md", "the markers around the proposal table are missing")
        return
    before, rest = text.split(TABLE_START)
    current, after = rest.split(TABLE_END)
    wanted = build_table(documents)
    if current.strip() == wanted:
        return
    if write:
        path.write_text(f"{before}{TABLE_START}\n{wanted}\n{TABLE_END}{after}", encoding="utf-8", newline="\n")
        report.notes.append("README.md: table updated")
    else:
        report.error(
            "README.md", "the proposal table does not match the files. Run: python scripts/check_wpips.py --write-table"
        )


# --- numbers in a pull request --------------------------------------------------------------------


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def check_numbers(root, base, assigned, report):
    """A pull request may only add a number if an editor has added the label."""
    fork = git(root, "merge-base", base, "HEAD").strip()
    names = lambda commit: {n for n in git(root, "ls-tree", "--name-only", commit).splitlines() if NUMBERED.match(n)}
    old, new = names(fork), names("HEAD")
    for name in sorted(old - new):
        report.error(name, "numbered proposals must not be deleted or renamed")
    for name in sorted(new - old):
        if not assigned:
            report.error(
                name, 'only an editor can assign a number. An editor must add the "number-assigned" label to confirm it'
            )
        if name in names(base):
            report.error(name, "this number is already in use")


# --- links ----------------------------------------------------------------------------------------


def slugs(text):
    """Return the anchors that GitHub creates for the headings of a Markdown file."""
    seen, result = {}, set()
    for heading in re.findall(r"^#{1,6} +(.+?) *#*$", FENCE.sub("", COMMENT.sub("", text)), re.M):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        result.add(f"{slug}-{count}" if count else slug)
    return result


def find_links(text):
    """Return the targets of links in the text, and of the Discussion field in the header."""
    clean = re.sub(r"`[^`\n]*`", "", FENCE.sub("", COMMENT.sub("", text)))
    links = re.findall(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", clean)
    links += re.findall(r"^\[[^\]]+\]:\s*<?(\S+?)>?\s*$", clean, re.M)
    links += re.findall(r"(?<![(<\w])https?://[^\s<>)\]|\"']+", clean)
    links += re.findall(r"<(https?://[^>\s]+)>", clean)
    header, _ = parse_header(text)
    # The template holds an example address that ends in "...", not a real one.
    if header and re.match(r"https?://.*[^.]$", header.get("Discussion", "")):
        links.append(header["Discussion"])
    return {link.rstrip(".,;:") for link in links}


def check_local_link(root, path, link, report):
    where = path.relative_to(root).as_posix()
    target, _, anchor = link.partition("#")
    target = urllib.parse.unquote(target.partition("?")[0])
    if target.startswith("/"):
        file = root / target.lstrip("/")
    else:
        file = path.parent / target if target else path
    file = file.resolve()
    if root.resolve() not in [file, *file.parents]:
        report.error(where, f"link leaves the repository: {link}")
    elif not file.exists():
        report.error(where, f"broken link: {link}")
    elif anchor and file.suffix == ".md" and anchor.lower() not in slugs(read(file)):
        report.error(where, f"broken link: {link} (no such heading)")


def fetch(url):
    """Return (result, detail). The result is "ok", "broken" or "unsure"."""
    request = urllib.request.Request(url.partition("#")[0], headers={"User-Agent": "Mozilla/5.0 (link check)"})
    detail = ""
    for _ in range(2):
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                return "ok", str(response.status)
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                return "broken", f"HTTP {error.code}"
            detail = f"HTTP {error.code}"
        except urllib.error.URLError as error:
            detail = str(error.reason)
            if "getaddrinfo" in detail or "Name or service not known" in detail or "No address" in detail:
                return "broken", "the site does not exist"
        except (OSError, ValueError) as error:
            detail = str(error) or type(error).__name__
    return "unsure", detail


def check_links(root, report, web):
    remote = {}
    files = [p for p in root.rglob("*.md") if ".git" not in p.relative_to(root).parts]
    for path in sorted(files):
        for link in sorted(find_links(read(path))):
            if re.match(r"https?://", link):
                remote.setdefault(link, path.relative_to(root).as_posix())
            elif link.startswith("mailto:"):
                continue
            elif re.match(r"[a-z][a-z0-9+.-]*:", link, re.I):
                report.error(path.relative_to(root).as_posix(), f"this kind of link is not allowed: {link}")
            else:
                check_local_link(root, path, link, report)
    if not web:
        return
    private = os.environ.get("REPO_PRIVATE") == "true"
    if private:
        for url in [u for u in remote if u.startswith(REPO_URL)]:
            report.warn(remote.pop(url), f"not checked while this repository is private: {url}")
    report.notes.append(f"{len(remote)} link(s) to other sites checked")
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for (url, where), (result, detail) in zip(remote.items(), pool.map(fetch, remote)):
            if result == "broken":
                report.error(where, f"broken link: {url} ({detail})")
            elif result == "unsure":
                report.warn(where, f"could not check {url} ({detail})")


# --- main -----------------------------------------------------------------------------------------


def run(root, web=False, base=None, assigned=False, write=False):
    report = Report()
    documents = {}
    for path in sorted(root.iterdir()):
        name = path.name
        if path.is_dir() or not name.lower().startswith("wpip-") or name == "wpip-template.md":
            continue
        if not NUMBERED.match(name) and not UNNUMBERED.match(name):
            report.error(name, "the file name must be wpip-NNNN.md or wpip-draft-short-title.md")
            continue
        fields = check_document(path, report)
        if fields is not None:
            documents[int(NUMBERED.match(name).group(1))] = fields
    check_table(root, documents, report, write)
    check_links(root, report, web)
    if base:
        check_numbers(root, base, assigned, report)
    return report, documents


def main():
    parser = argparse.ArgumentParser(description="Check the format of the WPIPs in this repository.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--links", action="store_true", help="also check links to other sites")
    parser.add_argument("--base", help="the commit a pull request is compared with")
    parser.add_argument("--write-table", action="store_true", help="update the table in README.md")
    args = parser.parse_args()

    report, documents = run(
        args.root.resolve(), args.links, args.base, os.environ.get("NUMBER_ASSIGNED") == "true", args.write_table
    )
    for note in report.notes:
        print(f"NOTE     {note}")
    for warning in report.warnings:
        print(f"WARNING  {warning}")
    for error in report.errors:
        print(f"ERROR    {error}")
    print(f"{len(documents)} numbered WPIP(s), {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())

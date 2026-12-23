# Contributing

This guide is a short version of [WPIP-1](wpip-0001.md). If the two disagree, WPIP-1 is right.

## Before you write

1. Search the [proposal list](README.md#proposals) and
   [GitHub Discussions](https://github.com/xwindpay/wpips/discussions) for the same idea.
2. Start a discussion. Explain the problem first, then your idea.
3. If you found a security flaw, stop and follow [SECURITY.md](SECURITY.md) instead.

A bug in the node software that does not need a rule change belongs in the software's own repository, not here.

## Open a pull request

1. Copy [wpip-template.md](wpip-template.md) to `wpip-draft-short-title.md`.
2. Leave `WPIP: ?` and `Assigned: ?` as they are. **Do not choose a number.**
3. Fill in every section. If one does not apply, say so and give the reason.
4. Put only one proposal in each pull request.
5. Do not add your proposal to the table in the README. An editor does that when assigning the number.

## Run the checks on your computer

You need Python 3.10 or newer. Nothing else has to be installed.

```
python scripts/check_wpips.py --links
python -m unittest discover -s scripts
```

The same checks run on every pull request. They look at:

- file names and numbers
- header fields and required sections
- the table in the README
- broken links, both inside the repository and to other sites

A site that is down or blocks automated visits gives a warning, not an error.

## For editors

1. Check the format only. Do not judge whether the idea is good.
2. If the format is complete, choose the number, rename the file to `wpip-NNNN.md`, and fill in `WPIP` and `Assigned`.
3. Run `python scripts/check_wpips.py --write-table` to update the README.
4. Add the `number-assigned` label to the pull request. Without it, the check rejects any new number. Only people with write
   access to this repository can add labels.
5. If you are also an author of the proposal, say so in the pull request.
6. Look closely at any pull request that changes `scripts/` or `.github/`, because it can change the checks themselves.

## What must not be in this repository

- private keys, seed phrases, passwords, tokens or `.env` files
- IP addresses of servers
- personal data of users
- authors, votes or support that are not real
- claims of a connection with, or approval by, a government, a bank or another project

If you commit a secret by mistake, treat it as stolen. Replace it at once. Deleting the file is not enough, because it stays in
the Git history.

## License

By contributing, you release your work under [CC0 1.0 Universal](LICENSE).

# WindPay Improvement Proposals (WPIPs)

A WPIP is a public document that proposes a change to WindPay Chain, a standard for software that uses it, or a process
around it. This repository stores the proposals and their history.

> **A number is not approval.** A WPIP number only means that the document has the right format and can be discussed. It does
> not mean that the idea is good, that validators support it, or that it will ever run on mainnet. Always check the status.

## Proposals

<!-- wpip-table:start -->
| Number | Title | Authors | Type | Status |
|---|---|---|---|---|
| [1](wpip-0001.md) | WPIP Purpose and Process | EAMAM ABU ZAFOUR (@xwindpay) | Process | Review |
<!-- wpip-table:end -->

## Status

| Status | Meaning |
|---|---|
| Draft | It has a number. The author is still working on it. |
| Review | It is complete and open for public review. |
| Accepted | It met every requirement for its type. It is not running yet. |
| Active | It is in use. |
| Rejected | It did not get enough validator support. |
| Withdrawn | Its author stopped it. |
| Replaced | A newer WPIP took its place. |

## How to submit a proposal

1. **Discuss** your idea in [GitHub Discussions](https://github.com/xwindpay/wpips/discussions).
2. **Write** it using [the template](wpip-template.md). Name the file `wpip-draft-short-title.md` and leave the number as `?`.
3. **Open a pull request.** An editor checks the format and assigns the number. Do not choose a number yourself.
4. **Review.** People comment, and you improve the proposal.
5. **Code and tests**, then **testnet**.
6. **Validator support**, then **mainnet**, at a block or time announced in advance.

Some types need fewer steps. [WPIP-1](wpip-0001.md) has the full rules, and [CONTRIBUTING.md](CONTRIBUTING.md) has practical
help.

**Found a security flaw?** Do not open a proposal, discussion or issue. Follow [SECURITY.md](SECURITY.md).

## Who runs WindPay Chain

WindPay Chain is based on geth. It is a fork of BSC and uses Parlia consensus with delegated proof of stake (DPoS). It can
have up to 45 validators.

**As of 2026-12-24 there are 3 validators, and WindPay runs all of them.** Until independent validators join, validator
support for a WPIP is a decision by WindPay, not independent approval.

## Changes made before WPIP existed

Earlier changes to mainnet did not go through this process and have no WPIP number. They are listed in the
[windpay-mainnet](https://github.com/xwindpay/windpay-mainnet) repository, in
[WINDPAY-CHANGES.md](https://github.com/xwindpay/windpay-mainnet/blob/main/WINDPAY-CHANGES.md).

## License

Everything in this repository is released under [CC0 1.0 Universal](LICENSE).

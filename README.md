# CSV handoff checks for Knolo

Two parcels traded their arrival notes. Every column still contains the right set of values, and the shipment still totals 1.740. Should a receiving agent release it?

**Hold the shipment.** Match each note to its parcel against an independently approved copy. This [Lane 3 example](https://github.com/HiveForensics-AI/knolo-core/issues/294) pairs a searchable V5 Knowledge Image with a small executable test of that advice. All records are synthetic.

## Reproduce the search

Use Node.js 22 and npm in this directory. Only dependency installation needs the npm registry or a populated local cache.

```sh
npm ci --ignore-scripts --no-audit --no-fund
node demo.mjs
```

The script builds three Markdown guides with Knolo Box, checks the public export, mounts the image by digest and state root, and runs the published MCP server over local stdio. It searches for each quoted title and requires the expected document as the first hit. An unrelated phrase must return zero hits.

| Search phrase | Decision the guide helps with |
| --- | --- |
| [Twin note columns](src/01-column-contract.md) | Keep both same-named columns by position. |
| [Missing cell versus empty cell](src/02-record-evidence.md) | Identify a short record even when quoted text spans lines. |
| [Balanced totals can hide a changed record](src/03-release-check.md) | Compare the original pairings before release. |

The last query generates a fresh receipt. The script runs `knolo receipt export --redact`, `verify` and `cite`, checks the saved image byte for byte, and replays the saved receipt. A copy with an altered hit count must fail. The script removes its temporary mount and audit directory on exit. No chat, memory, hosted model or external search service is used.

## Inspect the saved proof

[Pin](pack/pin.json) for [files.v5](pack/files.v5)

```text
sha256     d2bc27a12eeed93fc521af07473022d455fb1ff7f17078a705f4dacdbe542197
stateRoot  sha256-6a9a5ccdcb79f620fe58fc11092031137c9656221461a0b26d64423f753271cb
```

Run these commands to reproduce [verify.json](pack/verify.json) and [cite.json](pack/cite.json) from the [portable receipt](pack/receipt.json).

```sh
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify pack/receipt.json --pack pack/files.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite pack/receipt.json --pack pack/files.v5
```

The receipt checks the integrity of a recorded query and its replay against this image. It cannot establish whether the advice is correct, who approved a delivery, or whether any particular CSV was checked. The public bundle omits the caller but keeps the synthetic query. New receipts have fresh IDs and timestamps. Use `node demo.mjs --build` only to replace the saved artifacts intentionally. After changing a guide, update the pin above as well.

## Try the independent CSV check

Python 3.11+ and its standard library suffice. On Windows, `py -3` can replace `python`.

```sh
python -B examples/verify_delivery.py
python -B -m unittest discover -s examples -p "test_*.py"
python -B examples/verify_delivery.py examples/swapped.csv
```

The original and a differently quoted equivalent pass. The final command intentionally exits with status 1 and reports the swapped fields. The tests also exercise a missing field and all 24 permutations of the arrival notes. Only the original pairing passes. The check assumes the exact delivery contract and trusted [reference rows](examples/expected.json) supplied for this exercise.

Based on Knolo's [pack and mount guide](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/pack-share-mount.md), [portable receipts](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/receipt-bundle.md) and [verified answers](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/verified-answer.md). Versions are pinned in [package-lock.json](package-lock.json).

The source, synthetic examples and image are available under [Apache-2.0](LICENSE). An AI coding agent (OpenAI Codex) wrote the materials and ran the tests for this submission.

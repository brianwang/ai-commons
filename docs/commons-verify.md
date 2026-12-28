# commons-verify

Use `commons_verify.py` to record and verify the exact bytes of selected public or redacted reports. It requires Python 3.11 or later. Manifest creation and integrity checks use the Python standard library. Timestamp commands use the [OpenTimestamps client](https://github.com/opentimestamps/opentimestamps-client), which must be on `PATH`.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install opentimestamps-client==0.8.0
```

## Create and check a manifest

From the directory containing the reports, list each file you intend to publish. Input paths on the command line are relative to your working directory. The manifest stores paths relative to its own directory, and each input must be a regular file below that directory.

```sh
python commons_verify.py manifest SHA256SUMS report.md totals.csv
python commons_verify.py verify SHA256SUMS --integrity-only
```

The manifest contains one SHA-256 digest and relative path per line, sorted by path. An existing manifest is kept intact. Keep the original files alongside the manifest in the same relative layout. The integrity check reads only files listed in the manifest. Keep the input directory stable while creating, stamping, or verifying a manifest.

## Request and upgrade a timestamp

```sh
python commons_verify.py stamp SHA256SUMS
python commons_verify.py upgrade SHA256SUMS.ots
```

`stamp` checks each file locally before passing the manifest to OpenTimestamps. The client sends a cryptographic commitment to public timestamp calendars. `upgrade` can contact calendars to retrieve attestations for the proof. File contents and manifest paths stay local during these operations. When `upgrade` writes a new proof, `ots` keeps the previous receipt as `<PROOF>.bak`. Preserve the backup elsewhere if that name already exists and you want to upgrade again. Keep the `.ots` file with the original manifest and reports. A pending receipt needs an upgrade before it can establish a Bitcoin timestamp.

## Verify a Bitcoin timestamp

Run a trusted, synchronized Bitcoin Core mainnet node with RPC accessible on the same machine and with local authentication configured for `ots`. The verification commands use the client's default local Bitcoin Core RPC configuration. They disable the timestamp cache and public calendar lookups.

```sh
python commons_verify.py verify SHA256SUMS
python commons_verify.py verify SHA256SUMS --proof archive/release.ots
python commons_verify.py verify-file CHARTER.md CHARTER.md.ots
```

`verify` checks the listed files, then checks the proof against the digest of the manifest bytes it just validated. By default it reads `<MANIFEST>.ots`. The last command checks the existing charter proof directly and can be run from the repository root. Both commands return a nonzero status if Bitcoin verification fails, including when the proof is still pending or the node is unreachable. `--integrity-only` requires only the manifest and its listed files and skips the timestamp check.

A verified timestamp shows that the committed bytes existed by the time recorded in the Bitcoin block. The accuracy of accounts, identity of their authors, and fulfillment of deliveries require separate evidence.

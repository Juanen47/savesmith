# vendor/poc

PS5 Data Transfer code (console discovery, pairing, download, metadata and send-back) from
[GarlicTransfer](https://github.com/earthonion/GarlicTransfer) by earthonion, licensed under GPL-3.0
(`LICENSE-GarlicTransfer`). Copied unchanged from the commit in `poc/UPSTREAM_COMMIT`; only the Python modules and
`templates/single-save.db` are included (not the PS5 payload binaries in `local_worker/` and `ncdt_oracle/`).

Savesmith runs these modules as GarlicTransfer's own app does (`python -m poc.dt_discovery`, `poc.dt_pair`,
`poc.dt_backend download`, `poc.dt_metadata`, `poc.dt_source`), with the key oracle pointed at Savesmith's local relay
to GarlicSaves (`core/keyrelay.py`).

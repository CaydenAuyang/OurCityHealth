# v3 data

Versioned files written by `v3/pipeline` and read by `v3/site`. Nothing here is edited by hand. A test fails if a file differs from what the pipeline builds.

The contract is `v3/docs/DATA_CONTRACT.md`. The JSON Schemas are in `schemas/`.

Today this folder holds Hong Kong, New York and London, built from the published data of the fall 2026 study "Measuring What Matters" with no new data pulls and no model calls. `manifest.json` names the study commit and carries a hash of every file.

```sh
cd v3/pipeline
python -m och_pipeline build      # rewrite this folder
python -m och_pipeline validate   # check it against the contract
```

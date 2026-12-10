"""The real BigQuery client for ``och_pipeline.bq.run``. Needs ``google-cloud-bigquery`` and
credentials: the service-account key text in ``OCH_GCP_SA_JSON`` when that variable is set
(a cloud session), otherwise application-default credentials (on Cayden's Mac: the study's
setup). Imported only when a pull runs, so tests and CI never need Google's libraries.

Tables are written with ``CREATE OR REPLACE TABLE ... AS``, so the byte cap applies to the
statement that writes them. Reading a finished table back uses the table-read API, which is
not billed as a query.
"""

from __future__ import annotations

import csv
import gzip
import json
import os
from pathlib import Path
from typing import Any


class BigQuery:
    def __init__(self, project: str, location: str = "US"):
        from google.cloud import bigquery  # noqa: PLC0415

        self._bq = bigquery
        info = os.environ.get("OCH_GCP_SA_JSON")
        if info:
            from google.oauth2 import service_account  # noqa: PLC0415

            creds = service_account.Credentials.from_service_account_info(json.loads(info))
            self.client = bigquery.Client(project=project, credentials=creds)
        else:
            self.client = bigquery.Client(project=project)
        self.project = project
        self.location = location

    def dry_run(self, sql: str) -> int:
        cfg = self._bq.QueryJobConfig(dry_run=True, use_query_cache=False)
        return int(
            self.client.query(sql, job_config=cfg, location=self.location).total_bytes_processed
        )

    def execute(self, sql: str, maximum_bytes_billed: int) -> tuple[Any, int]:
        cfg = self._bq.QueryJobConfig(
            maximum_bytes_billed=int(maximum_bytes_billed), use_query_cache=False
        )
        job = self.client.query(sql, job_config=cfg, location=self.location)
        rows = job.result()
        return rows, int(job.total_bytes_billed or 0)

    def ensure_dataset(self, dataset: str) -> None:
        ds = self._bq.Dataset(f"{self.project}.{dataset}")
        ds.location = self.location
        self.client.create_dataset(ds, exists_ok=True)

    def drop(self, table: str) -> None:
        self.client.delete_table(table, not_found_ok=True)

    def download(self, table: str, out: Path) -> int:
        """Write a table to a gzipped CSV. Returns the number of rows."""
        t = self.client.get_table(table)
        out.parent.mkdir(parents=True, exist_ok=True)
        n = 0
        with gzip.open(out, "wt", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow([f.name for f in t.schema])
            for row in self.client.list_rows(t, page_size=50_000):
                w.writerow(list(row.values()))
                n += 1
        return n

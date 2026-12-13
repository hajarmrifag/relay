"""Resolve source references against immutable, hash-verified Parquet rows."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .contracts import digest
from .errors import RelayError
from .models import EvidenceRecord, EvidenceRef, utc_cutoff


def reference(
    row: dict[str, Any], table: str, source_id: str, fragment: str | None = None
) -> EvidenceRef:
    return EvidenceRef(
        row["dataset_id"],
        row["dataset_version"],
        table,
        row["shift"],
        source_id,
        row["source_sha256"],
        int(row["source_row"]),
        row["transform_version"],
        fragment,
    )


class EvidenceResolver:
    def __init__(
        self,
        generation: Path,
        manifest: dict[str, Any],
        allowed: frozenset[str],
        cutoff: datetime | None,
    ) -> None:
        self._generation = generation
        self._manifest = manifest
        self._allowed = allowed
        self._cutoff = cutoff

    def resolve(self, ref: EvidenceRef) -> EvidenceRecord:
        if ref.table not in self._allowed:
            raise RelayError(
                "EVIDENCE_SCOPE",
                "Source type is outside this query interface.",
                "Historical interfaces admit observations/events only. Use an explicit retrospective interface for snapshots; QA labels are never admitted.",
                table=ref.table,
            )
        manifest = self._manifest
        if (ref.dataset, ref.version, ref.transform_version) != (
            manifest["dataset"],
            manifest["dataset_version"],
            manifest["transform_version"],
        ):
            raise RelayError(
                "EVIDENCE_VERSION",
                "Evidence version does not match this reader generation.",
                "Open the generation that produced the evidence reference.",
            )
        matches = [
            f
            for f in manifest["files"]
            if f["sha256"] == ref.file_sha256
            and f["table"] == ref.table
            and f["shift"] == ref.shift
        ]
        if len(matches) != 1 or ref.source_row < 0 or ref.source_row >= matches[0]["rows"]:
            raise RelayError(
                "EVIDENCE_REFERENCE",
                "File hash, type, shift or row does not resolve.",
                "Use the original evidence reference, including its zero-based source row.",
            )
        item = matches[0]
        path = self._generation / "sources" / item["path"]
        if digest(path) != ref.file_sha256:
            raise RelayError(
                "EVIDENCE_CHECKSUM",
                "Evidence Parquet failed its hash check.",
                "Re-ingest verified inputs; do not use this modified generation.",
            )
        parquet = pq.ParquetFile(path)
        row_index = ref.source_row
        record: dict[str, Any] | None = None
        for index in range(parquet.num_row_groups):
            count = parquet.metadata.row_group(index).num_rows
            if row_index < count:
                record = parquet.read_row_group(index).slice(row_index, 1).to_pylist()[0]
                break
            row_index -= count
        if record is None:
            raise RelayError(
                "EVIDENCE_REFERENCE", "Source row is unavailable.", "Rebuild the generation."
            )
        actual_id = (
            str(record["id"])
            if "id" in record
            else "|".join(str(record[k]) for k in ["kit_id", "color", "size"])
        )
        if actual_id != ref.source_id:
            raise RelayError(
                "EVIDENCE_ID",
                "Evidence source ID and source row disagree.",
                "Use the unchanged source reference.",
                expected=actual_id,
                supplied=ref.source_id,
            )
        if self._cutoff is not None and utc_cutoff(record["created_at"]) > self._cutoff:
            raise RelayError(
                "FUTURE_EVIDENCE",
                "Source observation is later than this reader's cutoff.",
                "Use an eligible observation or explicitly open a later historical cutoff.",
            )
        if ref.fragment is not None:
            try:
                if not isinstance(ref.fragment, str) or len(ref.fragment) > 128:
                    raise ValueError("invalid fragment type/length")
                match = re.fullmatch(
                    r"(diagnostics\.statuses|dependencies)\[(0|[1-9][0-9]*)\]", ref.fragment
                )
                if match is None:
                    raise ValueError("fragment must use canonical nonnegative array syntax")
                field, digits = match.groups()
                if field == "diagnostics.statuses" and ref.table in {
                    "robot_state_raw",
                    "robot_state_cleaned",
                }:
                    array = json.loads(record["diagnostics"])["statuses"]
                elif field == "dependencies" and ref.table == "operations" and self._cutoff is None:
                    array = json.loads(record["dependencies"])
                else:
                    raise ValueError("unsupported fragment for this source type/interface")
                if not isinstance(array, list) or len(digits) > len(str(len(array))):
                    raise ValueError("fragment index outside source array")
                fragment_index = int(digits)
                if not 0 <= fragment_index < len(array):
                    raise ValueError("fragment index outside source array")
            except (KeyError, ValueError, IndexError, TypeError) as exc:
                raise RelayError(
                    "EVIDENCE_FRAGMENT",
                    "Evidence fragment does not resolve.",
                    "Use canonical diagnostics.statuses[N] or retrospective dependencies[N], with an in-range nonnegative integer.",
                ) from exc
        semantics = (
            "historically_observed_record"
            if self._cutoff is not None
            else "explicit_retrospective_source_record"
        )
        return EvidenceRecord(ref, item["path"], item["url"], record, semantics)

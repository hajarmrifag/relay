# Data sources, permissions and provenance

Verification date: 11 December 2026. Data access succeeded. The repository contains derived reports and figures; original archives, Parquet files and the paper remain under ignored `.local/` storage. No independent datasets have been combined.

## Primary archival source

**MoRoOp 1.1.0**, Jan-Felix Klein, KTH Royal Institute of Technology; contributors Yongkuk Jeong, Erik Flores-García, Magnus Wiktorsson and Jannicke Madeleine Baalsrud Hauge are listed in the [KTH record](https://datarepository.kth.se/records/sng0b-6s915). Preserve the canonical contributor names in `provenance/kth_record.json` when producing formal citations.

- Version DOI: [10.71775/kth.sng0b-6s915](https://doi.org/10.71775/kth.sng0b-6s915).
- Publication date: 23 November 2026. KTH latest-version endpoint returned this record, version index 3, `is_latest: true` at verification.
- Archive: [MoRoOp_V_1_1_0.zip](https://datarepository.kth.se/api/records/sng0b-6s915/files/MoRoOp_V_1_1_0.zip/content), 14,897,417 bytes.
- Published MD5: `4cc78f7bb32241fdb7288f585659f8cb` (verified after download).
- Measured SHA-256: `67aeb79377cafc5f5691af1e2e0aa617ebd632d1203b16cf8456156d045f6c1d`.
- Individual extracted paths, byte sizes and SHA-256 values: [files.sha256.json](provenance/files.sha256.json).
- Pinned machine-readable download definition: [dataset.lock.json](provenance/dataset.lock.json).

Release 1.1.0 adds QA data. KTH's version notes say 1.0.1 fixed an export bug that misspelled the dependencies column and left its values null. Do not use 1.0.0 for dependency analysis. RELAY does not silently substitute the paper's older release.

## Hugging Face mirror

[Self-Organizing-Production-Logistics/MoRoOp](https://huggingface.co/datasets/Self-Organizing-Production-Logistics/MoRoOp) was inspected through its API and pinned dataset card. At verification:

| Reference | Commit | Type |
|---|---|---|
| main | `f453772c9d209988df2f171bb3e5a5f3443d9fa5` | mutable branch, pinned here by commit |
| 1.1.0 | `9153865e034a7fdd68d374d4851f42f639cfa0e8` | branch, **not a tag** |
| 1.0.1 | `9051cb4653648b625999608367eced435e0b3991` | tag |
| 1.0.0 | `08bff54c06b153b66b1b3f5029a03c0820dba329` | tag |

Use KTH as the source of record. Never use an unpinned `main` download as a reproducible input. Any mirror comparison is recorded in `provenance/mirror_comparison.json`; only claim byte identity for files actually compared. RELAY's default downloader uses KTH and requires no Hugging Face token.

The card incorrectly describes dispatch events as containing a `job_id`; the actual schema has `operation_id` only. Join events → operations → jobs. The card says the QA methodology is covered in the descriptor paper, but the inspected arXiv v1 describes release 1.0.1 and does not establish a detailed QA evaluation protocol. Treat QA metadata as labels, not independent operational ground truth.

## Paper and toolkit

Klein, J.-F. and Jeong, Y. (2026), *Autonomous mobile robot operations in production logistics: a dataset of jobs, dispatch events and robot states*, [arXiv:2610.02428v1](https://arxiv.org/abs/2610.02428v1), submitted 1 October 2026. The arXiv abstract page advertised v1 as the latest version during verification. Submission to Scientific Data is stated; peer-review acceptance is not established. The paper's data version of record is **1.0.1**, [KTH vx0cq-w7h93](https://datarepository.kth.se/records/vx0cq-w7h93), not the current 1.1.0 release. The downloaded versioned PDF's hash is in [document_sources.json](provenance/document_sources.json).

[MoRoOp Dataset Toolkit](https://github.com/JaFeKl/moroop-dataset-toolkit): current inspected HEAD `2529c9d3dddde3165f5f622db1161e2cf80e56f0`. `git ls-remote` verified the exact Git tag **1.0.0** at `9d2478f7c7e51636723d2e98b3699fb2988f7a65`; the paper calls the release `v1.0.0`. Its archived concept reference is [Zenodo 22809725](https://doi.org/10.5281/zenodo.22809725), which resolves to version record [22809726](https://doi.org/10.5281/zenodo.22809726), version 1.0.0, MIT, published 17 September 2026. The toolkit README defaults to dataset 1.0.1. It was inspected for provenance, not installed, executed or copied into RELAY. RELAY's ingestion and analysis scripts are independently implemented. [OperationDispatcher](https://github.com/JaFeKl/OperationDispatcher) is the associated control software named by the paper; RELAY does not command a robot or claim to reproduce that controller.

## Licence and attribution

KTH rights metadata and the HF card both identify **CC BY 4.0** for MoRoOp. The paper also displays CC BY 4.0. The [licence deed](https://creativecommons.org/licenses/by/4.0/) and [legal code](https://creativecommons.org/licenses/by/4.0/legalcode) permit sharing and adaptation, including commercial reuse, with attribution, licence links, change notices, and no implication of endorsement or additional restrictions.

The toolkit is separately **MIT** licensed, copyright 2026 Jan-Felix Klein; the verified licence text and blob identifier are retained in `provenance/TOOLKIT_LICENSE.txt` and `provenance/toolkit.lock.json`. Dataset permissions and software permissions are not interchangeable.

Attribution for RELAY's derived outputs: “Based on MoRoOp 1.1.0, Jan-Felix Klein and contributors, KTH Royal Institute of Technology, https://doi.org/10.71775/kth.sng0b-6s915, CC BY 4.0. RELAY computed aggregate audits, selected incident evidence and visualisations; the upstream data was not altered.” Figures carry a compact attribution footer. Generated data-derived reports, tables, dictionary and figures retain CC BY 4.0; the project's MIT code licence does not relicense the underlying data. No endorsement is claimed. Raw redistribution is permitted under those terms but is unnecessary here: Git excludes the download, and scripts retrieve it from the source.

## Physical measurement versus generated workload

The paper documents one wheel.me AMR in the KTH IPU laboratory. Robot position, reported velocity, battery and diagnostics originate from the physical system, with ingestion and curation described by the authors. Jobs, due dates, selected kits, and station processing/waiting times were generated by fixed stochastic rules. Station waiting times are not measurements of human productivity. This is not commercial Geek+ warehouse data, a fleet deployment, or representative industrial reliability evidence.

## Secondary sources: deferred and separate

[CODECO Zenodo 19694579](https://zenodo.org/records/19694579) advertises version v1, CC BY 4.0, a TurtleBot3/ROS2/Nav2/Kubernetes/Prometheus testbed. Its displayed file inventory contains **README.html only**; a substantive robot dataset was not downloaded or validated in Phase 01. [Eclipse Manufacturing-AMR](https://gitlab.eclipse.org/eclipse-research-labs/codeco-project/datasets/manufacturing-amr) loaded only a project shell through the web reader. Actual payload availability, Git revision, schema and per-file permissions remain future investigation. No CODECO statistics or joined incident examples appear in RELAY reports.

## Source access limitations

The web reader could not open the KTH record, but direct HTTPS API and archive access succeeded. Unauthenticated GitHub metadata calls encountered HTTP 403 rate limiting; authenticated CLI and Git refs verified toolkit information. The arXiv HTML transfer was incomplete and the direct abstract request timed out; the versioned PDF downloaded and parsed successfully, and the web abstract and HTML were readable. These failures are retained in `source_capture.json` where captured. They are not replaced with invented source content.

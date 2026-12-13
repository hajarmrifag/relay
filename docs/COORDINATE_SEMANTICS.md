# Coordinate and unit evidence

The pinned [MoRoOp paper v1 PDF](https://arxiv.org/pdf/2610.02428v1) provides more unit information than the Parquet schema metadata. The original Phase 01 dictionary remains frozen; the following source inspection records the additional evidence used for Phase 03 figures. The local PDF is pinned in [document provenance](../provenance/document_sources.json), SHA-256 `2f2de90946e138a9653cac126cbf10a23ed186143bcd24835cf985e385553e74`.

| Fields | Available evidence | Permitted interpretation |
|---|---|---|
| `pos_x`, `pos_y` | Paper Table 6: robot position in the map reference frame; PDF page 19, Fig. 6b labels position coordinates in metres | Recorded map-frame coordinates, using the paper's metre convention |
| `velocity_x`, `velocity_y` | PDF page 18, Fig. 5b labels linear velocity in m/s; Table 6 identifies translational components | Actual component samples; plotted speed is `hypot(velocity_x, velocity_y)` under that convention |
| `pos_theta`, `velocity_omega` | Orientation and angular velocity are recorded; inspected schema/paper table does not specify an explicit unit/convention for these fields | Preserve values without asserting radians/degrees or drawing headings |
| Navigation identifiers | Position/destination identifiers are recorded, with nullable fields | Identifiers only; no metric station geometry or inferred route |
| Charge fields | Separate reported wheel charge-state values and charging flags | Original reported values; no inferred battery capacity, energy use or battery health |

The inspected sources do not establish an externally calibrated world origin, axis alignment, transform into a surveyed warehouse plan, map accuracy or a verified unit for every angular field. RELAY therefore produces time-domain observation figures, with no synthetic floor plan or spatial trajectory interpolation. Speed points represent actual recorded samples, not continuous movement or obstruction duration. A matching diagnostic/timeout timestamp does not establish causation.

Reinspect the pinned source locally with `pypdf.PdfReader('.local/sources/paper.pdf').pages[17:19]` and the extracted text; downloading a new paper version requires a new provenance record. The source is one laboratory robot with experimentally generated workloads, not commercial warehouse/fleet geometry.

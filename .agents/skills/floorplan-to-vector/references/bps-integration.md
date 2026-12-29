# Optional BPS integration

Read this only when modifying or verifying BPS. Standalone vector reconstruction does not need a BPS checkout, server, account or provider key.

The BPS shared geometry contract lives in `tools/floorplan_vector_assistant/geometry.py`; SVG/DXF/PDF export is in `exporters.py`. The host adapter `services/api/app/floorplan_geometry.py` prepares common artifacts for both the dedicated vector assistant and the older floor-plan image import. `vector_service.py` and `floorplan_service.py` call that adapter. Preserve the distinction between source-coordinate `floorplan.json`, derived `vector_model.json` and canonical building surfaces.

When integrating an improvement:

- Route both entry points through the common baseline/width/opening engine. Do not reintroduce a second wall snap or generic door-width expansion in the canonical adapter.
- Pass geometry options consistently: `normalize_wall_thickness`, optional source-supported `wall_classes`, `wall_assignments` and `protected_gaps`. The UI can expose a simple default-on thickness-family toggle; detailed reviewed classes remain in geometry data.
- Write re-exports and recalibrations into a new run directory. Keep the original image, old geometry and previously generated artifacts intact. Updating shared code does not retroactively rewrite earlier drawings.
- Verify DXF generation and the authenticated file-download route from both interfaces. Re-exporting existing geometry can be tested locally without invoking an image provider or creating paid recognition requests.
- Keep energy-model calibration separate from drawing estimates. An authorized estimated drawing stays explicitly estimated; it must not silently supply measured engineering dimensions.

The standalone skill vendors the pure engine under `scripts/vector_engine`. Its `engine_manifest.json` records bundled file hashes. A later BPS update does not automatically update this copy. Review and synchronize compatible pure modules deliberately, then rerun standalone input/export checks; do not replace the independent CLI with an absolute import of a local BPS path.

Relevant acceptance checks are geometric invariants (width families, real gap preservation and door attachment), CAD reopening/audit, print scale, both host entry points, and output preservation. Clearly report whether a change was deployed to the host, applied to one drawing, or only added to the global skill.

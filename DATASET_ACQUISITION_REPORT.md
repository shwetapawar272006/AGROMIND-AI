# Dataset Acquisition Report

Report date: 2026-12-09

This pass did **not** download new datasets. It inventoried and packaged the datasets already present in the workspace, along with processed splits, registry, validation report, and source/license notes.

| Family | Present in workspace | Current status / limitation |
|---|---|---|
| Crop recommendation | Yes | Raw CSV and processed splits |
| Crop production / yield | Yes | Processed splits and trained artifact |
| Soil health | Yes | SoilGrids India reference data; not a lab test |
| Plant disease | Yes | PlantDoc subset; redistribution terms need review |
| Pest | Yes | Local train/test folders and model; source terms need review |
| Fertilizer | Yes | Small labeled dataset; source/license review needed |
| Weather / rainfall | Yes | Historical/reference files; live observations require network |
| Market prices | Yes | Historical AGMARKNET-era files; not live prices |
| Irrigation | Yes | Historical/reference data and processed split |
| Satellite | Metadata only | STAC sample; imagery and valid bands not confirmed |
| Crop calendar | Yes | ICAR reference JSON |
| Demand | Yes | Reference CSV; production statistics coverage is limited |

No download was attempted in this pass, so there were no download successes or failures to report. The existing acquisition scripts can require network access and/or credentials (including Kaggle and data.gov.in). Verify source terms before public redistribution; the ZIP is supplied for the user's project use and is not a rights determination.

# External water-quality data audit

The original 3,276-row dataset contains nine numeric measurements and a source
dataset label. It has no usable site/date fields for geographical or temporal
validation. The missing-measurement experiment found zero approved patterns.
Two public Central Ground Water Board (CGWB) tables supplied real measurements
for a separate Karnataka groundwater comparison. The original split and
potability labels remain unchanged.

## Sources used for the regional model

The [reduced measurement extract](data/external/cgwb_karnataka.csv) contains
only source identifiers and four numeric fields. The published PDF tables were
read through the web document reader after the bulk CSV connection failed.
The extract transcribes selected fields from tables published by the Central
Ground Water Board, Department of Water Resources, RD & GR, Ministry of Jal Shakti,
Government of India. See the [CGWB copyright policy](https://cgwb.gov.in/en/copyright-policy).
No external records were assigned drinkability labels.

| Publication | Table and serials | Fields used in source order |
|---|---|---|
| [CGWB South Western Region, Karnataka Ground Water Year Book 2020–21](https://www.cgwb.gov.in/old_website/Regions/SWR/Reports/KARNATAKA_GW%20Year%20Book%202020-2021.pdf#page=165) | Annexure IV, 2019–20 chemistry, 1–818 | Serial, district, site, pH, EC, TH and SO₄. After removing table padding these are columns 1, 2, 3, 4, 5, 6 and 14. |
| [CGWB, Karnataka groundwater quality report](https://cgwb.gov.in/cgwbpnm/public/uploads/documents/1706797421273160673file.pdf#page=80) | NHS basic parameters 2022–23, 1–1,224. The report describes May 2022 monitoring. | Serial, site, district, pH, EC, TH and SO₄ in columns 1, 2, 3, 6, 7, 8 and 16. |

The table extraction joined wrapped lines by consecutive serial, removed
column-number prefixes on page boundaries and preserved site spelling.
The campaign and serial identify each source record. The campaign is a
reporting period, not a fabricated sample timestamp. The four retained fields
had no blanks. Zero sulfate values occur in 5 earlier and 72 later rows.
They remain as reported because a consistent detection limit was unavailable.

| Input | Meaning | Earlier range | Later range |
|---|---|---:|---:|
| ph | pH units | 3.81–11 | 5.72–10.92 |
| Conductivity | EC in µS/cm at 25 °C | 100–9,980 | 33–10,600 |
| Hardness | Total hardness in mg/L as CaCO₃ | 5–1,890 | 15–2,740 |
| Sulfate | SO₄ in mg/L | 0–2,980 | 0–2,290 |

The trainer checks continuous serials, valid values and district alignment.
It quarantines both 2022–23 entries for Kailancha with conflicting values
(897 and 902) and both records with identical four-field vectors at different
sites (438 and 535). Identical measurements need not prove duplication.
This conservative exclusion leaves 818 earlier and 1,220 later rows.
District aliases are listed in [the training module](jalrakshak/groundwater_profiles.py).
[Vijayanagara was formed from Bellary](https://vijayanagara.nic.in/en/history/),
so those records share one geographical group.

Each of five tests uses later records from six district groups held out of
both training and validation in that fold. Groundwater profiles benefit from
the regional measurements on the same held-out rows and geometry. See the
[evaluation](artifacts/cgwb-profiles/evaluation.json) for source hash, counts,
splits, scope and comparisons. Differences in sampling protocols, groundwater
sources and laboratory reporting limit transfer to other locations and media.
The four shared field names do not resolve unknown units or measurement
methods in the original potability data. The pooled fit is exploratory only.

## Other sources investigated

| Official source | Verified from source documentation | Compatibility and access |
|---|---|---|
| [CGWB chemical groundwater measurements through the National Water Data Portal](https://nwdp.nwic.gov.in/dataset/ground-water-quality-manual-chemical-parameters-cgwb-f-gfg) | Manual chemical measurements with station identifiers, dates and geographical hierarchy. Includes pH, electrical conductivity, TDS, sulfate and hardness. | The [Karnataka CSV resource](https://nwdp.nwic.gov.in/dataset/ground-water-quality-manual-chemical-parameters-cgwb-f-gfg/resource/cc81aa13-9628-4f64-aab7-7b414282a9fa) covers an advertised 1961–2025 range and lists the license as Other (Open). Direct CSV and datastore requests were unavailable here. Actual dates, station coverage, units, duplicate rate and missingness could not be verified from bytes. |
| [CPCB National Water Quality Monitoring Programme](https://cpcb.gov.in/nwmp-data-2024) | Annual national ambient-water monitoring, with reports by waterbody and parameter group. | The reviewed listing offers PDFs. It does not establish a compatible row-level table with the nine JalRakshak features, exact units, sampling events and comparable labels. |
| [USGS discrete samples](https://waterdata.usgs.gov/download-samples) and [EPA Water Quality Portal](https://waterqualitydata.epa.gov/) | Public discrete monitoring measurements with sampling locations, dates and observed properties. | A bounded historical CSV query failed to connect from this session. US monitoring locations would be a separate transfer set and monitoring measurements would still need site, sample medium, method, qualifier and unit reconciliation. |

A threshold exceedance, ambient source type or absent test cannot stand in
for the original dataset label. Additional data for measurement regression
would require its own masking and transfer study.
TDS may be considered for `Solids` only after resolving the project dataset's
source scale and measurement method. No direct mappings have been established
for chloramines, organic carbon, trihalomethanes or turbidity in the selected
chemical resource.

For an expansion experiment, preserve source identifiers, sampling date,
sample medium, analyte, unit, method, qualifier and raw value. Join only
measurements from the same verified sampling event and use a deterministic
duplicate key. Retain qualifiers and exclude unresolved conflicting values
from the corresponding target. Train on earlier measurements from training
stations, calibrate on a separate station/time block, and reserve later
measurements from distinct stations or districts for independent testing.
Compare the same measured targets and inputs against the original-data
baseline and a train-only median. Retain external data only when a documented
out-of-region or later-period test supports the improvement. The frozen
original partitions remain available for compatibility regression tests.

# What the viewer does, and how each part is checked

| feature | page | steps in `e2e/check.ts` that prove it |
| --- | --- | --- |
| [Alert list and map](alerts.md) | map | default address, list order, sort, arrow keys, map click, filters |
| [Marks](marks.md) | map | a mark survives a reload, clear removes it, `c` and `x` keys |
| [Report and export](report-and-export.md) | map | report tab, export, missing report |
| [Plot list and map](plots.md) | plot | list, sheets, map clicks, search, arrow keys, filters, links |

Not checked: how the pages look on a phone, the satellite pictures behind the maps
(they come from Esri's server, which the check never calls), two tabs open at once,
and browsers other than Chrome.

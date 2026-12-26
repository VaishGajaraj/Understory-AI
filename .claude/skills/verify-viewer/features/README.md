# What the viewer does, and how each part is checked

| feature | page | steps in `e2e/check.ts` that prove it |
| --- | --- | --- |
| [Alert list and map](alerts.md) | map | default address, list order, sort, arrow keys, map click, filters |
| [Marks](marks.md) | map | a mark survives a reload, clear removes it, `c` and `x` keys |
| [Report and export](report-and-export.md) | map | report tab, export, missing report |
| [Plot list and map](plots.md) | plot | list, sheets, map clicks, search, arrow keys, filters, links |
| Phone size | both | the map comes first and still works, every verdict in the report can be read |

Not checked: touch on a real phone (the check uses a phone-sized window and a mouse),
the satellite pictures behind the maps (they come from Esri's server, which the check
never calls), two tabs open at once, and browsers other than Chrome.

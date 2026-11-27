# RD2 extended track selection and AI speed profiles

NoobSolid26's PC mod raises the reported limit on Free Race track choices per championship from 10 to 30. The author reported crashes beyond 30 in that build. Some newly available car and track combinations still produced unusually slow opponents or braking in the wrong places. The follow-up describes experimental AI data changes and reports partial coverage of the new combinations. [Release announcement](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/toca-race-driver-2-extended-track-selection-moddb-release) · [AI research notes, September 29, 2026](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)

## Findings from RD2 PC

- The author traced missing AIB lookups to a 40 km/h fallback. A test with a very high fallback made opponents overshoot corners. The author also reported that a renamed profile loaded for Vintage Classics at Eastern Creek and that a new archive member loaded at Adelaide. [ModDB research notes](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)
- In the 529 profiles inspected, the count matched the value at byte offset 10. Each eight-byte record has a four-byte zero field and two 16-bit fields for speed and a tag. The author verified changes in braking at individual corners by changing their speed values. [ModDB research notes](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)
- The PC executable maps an internal vehicle identity to an AIB namespace. For example, `fm_0` and `fm_1` share a `Cardata` folder but request `vc` and `bs` profiles respectively. The article includes the PC namespace table and points to `Mech.csv` and `SimMech.csv` as ways to identify a vehicle in a donor archive. [ModDB research notes](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)

## Comparison with RD3 PS2

The reference RD2 PS2 disc also has class-specific AIB members. Road America's documented route package includes them alongside `roa.aid`. In RD3, the track importer changes the collision and route in the Oschersleben template and carries the template's AIB members forward. Tsukuba uses a separate authoring step that writes speed records for its generated code-10 route checkpoints. The Clio Cup trace requested `tqa5_rccu.aib` and read 17 records for 17 checkpoints. The nested `osc1.big` keeps the template's member names, including `osc1_rccu.aib` and `osc1_____.aib`. [RD2 PS2 disc inventory](ps2-disc-and-archives.md#race-driver-2-donor-disc) · [RD3 track package builder](../scripts/BuildRoadAmericaMod.py) · [Tsukuba verification](author-a-circuit.md#set-ai-braking-targets-for-tsukuba)

A read-only audit of the current combined pack (`local/tsukuba/pack-checkpoint-speeds-worldwide`) counted code-10 events in each decoded `osc1.ail`. It read the little-endian record count at offset `0x0A` in every AIB member in the nested `osc1.big`. Each archive contains 72 AIB members and all members within an archive report the same count.

| Layout | Route checkpoints | Records per AIB |
| --- | ---: | ---: |
| Road America Sunny and Rain | 14 | 14 |
| A1-Ring GP | 8 | 14 |
| A1-Ring Short | 7 | 14 |
| Foundry Oval | 3 | 14 |
| Tsukuba | 17 | 17 |

The A1-Ring and Foundry mismatches give us three candidates for tracing how the RD3 loader handles surplus records. A matching count establishes the number of records to compare. Checkpoint placement and the selected profile still need to be traced independently. RD3's fallback speed and its vehicle-to-namespace mapping also need their own verification.

The same pack's `events.big` contains 115 `CUSTOM` calendars. Their active round counts range from 6 to 18, with 18 in `v8suf.ini`. These are counts from the generated catalog. The RD3 menu and runtime capacity remains an open question. The save format has its own limit of 15 lap records per championship, which matters separately when extending a calendar. [Calendar builder](../scripts/BuildRoadAmericaMod.py) · [RD3 lap record layout](ps2-disc-and-archives.md#local-lap-records)

## Follow-up for the importer

1. Extend the read-only track audit to report the route tags, profile counts, and missing profile names for each built layout. Trace the requested name, loaded member or fallback, and consumed record count in an A1-Ring Clio Cup race and a second car class.
2. Compare the donor speed targets with the generated RD3 checkpoints by tag, order, and position along the lap. Prototype one verified profile conversion once the donor and target lookups are understood. Record the chosen member and fallback in the build report.
3. Compare baseline and converted packs in a full race and replay. Check braking and track limits through the affected turns, mandatory pit service where offered, and the cold-loaded autosave and ghost. Test calendar capacity separately by selecting an appended round, crossing the timing markers, and checking how its record is stored. [Import acceptance checklist](acceptance-checklist.md#import-acceptance-by-asset)

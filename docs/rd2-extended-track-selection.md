# RD2 extended track selection and AI speed profiles

NoobSolid26's PC mod raises the reported limit on Free Race track choices per championship from 10 to 30. The author reported crashes beyond 30 in that build. Some newly available car and track combinations still produced unusually slow opponents or braking in the wrong places. The follow-up describes experimental AI data changes and reports partial coverage of the new combinations. [Release announcement](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/toca-race-driver-2-extended-track-selection-moddb-release) · [AI research notes, September 29, 2026](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)

## Findings from RD2 PC

- The author traced missing AIB lookups to a 40 km/h fallback. A test with a very high fallback made opponents overshoot corners. The author also reported that a renamed profile loaded for Vintage Classics at Eastern Creek and that a new archive member loaded at Adelaide. [ModDB research notes](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)
- In the 529 profiles inspected, the count matched the value at byte offset 10. Each eight-byte record has a four-byte zero field and two 16-bit fields for speed and a tag. The author verified changes in braking at individual corners by changing their speed values. [ModDB research notes](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)
- The PC executable maps an internal vehicle identity to an AIB namespace. For example, `fm_0` and `fm_1` share a `Cardata` folder but request `vc` and `bs` profiles respectively. The article includes the PC namespace table and points to `Mech.csv` and `SimMech.csv` as ways to identify a vehicle in a donor archive. [ModDB research notes](https://www.moddb.com/mods/toca-race-driver-2-extended-track-selection/news/huge-modding-findings-toca-race-driver-2-extended-track-selection)

## Comparison with RD3 PS2

The reference RD2 PS2 disc also has class-specific AIB members. Road America's documented route package includes them alongside `roa.aid`. In RD3, the track importer changes the collision and route in the Oschersleben template and carries the template's AIB members forward. Tsukuba uses a separate authoring step that writes speed records for its generated code-10 route checkpoints. The Clio Cup trace requested `tqa5_rccu.aib` and read 17 records for 17 checkpoints. The nested `osc1.big` keeps the template's member names, including `osc1_rccu.aib` and `osc1_____.aib`. [RD2 PS2 disc inventory](ps2-disc-and-archives.md#race-driver-2-donor-disc) · [RD3 track package builder](../scripts/BuildRoadAmericaMod.py) · [Tsukuba verification](author-a-circuit.md#set-ai-braking-targets-for-tsukuba)

A read-only audit of the current combined pack (`local/tsukuba/pack-checkpoint-speeds-worldwide`) counted code-10 events in each decoded `osc1.ail`. It read the one-byte record count at offset `0x0A` in every AIB member in the nested `osc1.big`. Each archive contains 72 AIB members and all members within an archive report the same count. The new `ImportRd2Track.py audit` output lists the route checkpoints, member counts, short and surplus profiles, and malformed profiles.

| Layout | Route checkpoints | Records per AIB |
| --- | ---: | ---: |
| Road America Sunny and Rain | 14 | 14 |
| A1-Ring GP | 8 | 14 |
| A1-Ring Short | 7 | 14 |
| Foundry Oval | 3 | 14 |
| Tsukuba | 17 | 17 |

Two cold Windows Clio Cup runs loaded the imported A1-Ring grids. GP requested `tqa2_rccu.aib` with eight route checkpoints, and Short requested `tqa3_rccu.aib` with seven. Both loaded a header declaring 14 records and reported initial speeds of 161, 111, and 121 km/h. The RD3 parser at `0x00209078` iterates the route's checkpoint count. Within that loop, it uses 40 km/h when the record index reaches the count at byte `0x0A`. Surplus records are skipped. The parser also reads a signed adjustment in the last two bytes of a record. Retuning calls for the appropriate speed targets and adjustment values at the actual corners. See `local/modding-preview-combined/qa-rd3-aib-gp-loader/` and `qa-rd3-aib-short-loader/`.

A DTM run on the same GP slot requested `tqa2_dtmx.aib`. It also loaded 14 records for eight route checkpoints, with initial speeds of 269, 159, and 159 km/h. See `local/modding-preview-combined/qa-rd3-aib-dtm-loader/`.

The PAL RD2 PS2 disc has A1-Ring GP and Short route archives at sectors 803257 and 803292 of `RD2_1.HUG`. GP has 12 AIB members and Short has 11. Several profiles use a nonzero byte at `0x0B`, so reading a 16-bit count can give an incorrect result. Counts and adjustment values vary across donor profiles. Compare both fields with the selected RD3 car before copying either field into a generated pack.

The donor and imported code-10 checkpoints match by station number, distance, and low-byte tag for Road America, A1-Ring GP, and A1-Ring Short. On Short, the donor checkpoint at station 51 and 971.52 m uses a 16-bit tag of `0x0302`. The converted route retains tag `0x02`. Profile coverage depends on the donor class even when the checkpoint positions match. The GP DTM profile `a11_dt.aib` has eight records for eight checkpoints, while the Short DTM profile `a12_dt.aib` supplies five records for seven checkpoints, and the Road America Mustang profile `roa_fm68.aib` supplies eleven for fourteen. A direct rename into RD3 would therefore give the last two or three checkpoints its 40 km/h fallback. The meaning of the discarded high byte and the donor values in the final two bytes of each AIB record still need a runtime test. See `local/rd2-aib-checkpoint-alignment.log`.

The same pack's `events.big` contains 115 `CUSTOM` calendars. Their active round counts range from 6 to 18, with 18 in `v8suf.ini`. These are counts from the generated catalog. The RD3 menu and runtime capacity remains an open question. The save format has its own limit of 15 lap records per championship, which matters separately when extending a calendar. [Calendar builder](../scripts/BuildRoadAmericaMod.py) · [RD3 lap record layout](ps2-disc-and-archives.md#local-lap-records)

## Follow-up for the importer

1. Use the read-only audit and runtime trace to map the requested AIB names for additional RD3 car classes. Record which classes use the fallback before adding per-class profiles to the importer.
2. Compare the donor speed targets with the generated RD3 checkpoints by tag, order, and position along the lap. Prototype one verified profile conversion once the donor and target lookups are understood. Record the chosen member and fallback in the build report.
3. Compare baseline and converted packs in a full race and replay. Check braking and track limits through the affected turns, mandatory pit service where offered, and the cold-loaded autosave and ghost. Test calendar capacity separately by selecting an appended round, crossing the timing markers, and checking how its record is stored. [Import acceptance checklist](acceptance-checklist.md#import-acceptance-by-asset)

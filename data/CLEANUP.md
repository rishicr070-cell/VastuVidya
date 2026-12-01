# VastuVidya dataset cleanup journal

The build starts with the supplied 301 rows across 16 catalogue sheets. The first revised seed had **578 rows across 19 relations**. It added 34 water structures, 18 sites, 6 regions, one material link, 45 source publications, 159 structure observations, and 14 site observations. The row total excludes accounts, sessions, and audit events.

- Kept all 301 original rows. The importer checks for extra whitespace and found none in the source snapshot.
- Converted the imported town-plan citadel markers into Boolean values.
- Reassigned nine inscription links from the nearest structure to the relevant site. These include the Dholavira signboard, Lothal and Mohenjo-daro seals, and the Modhera temple reference.
- Marked the nine illustrative inscriptions as requiring review. The six remaining inscriptions have imported status until their specific attributions are checked. Moved records can fall into either category.
- Kept the workbook’s Hauz Khas year, marked it disputed, and added a cited observation recording Delhi Tourism’s different date. Preserved the unverified Tughlaq-stage assertion as supplied and flagged the citation gap.
- Added a cited 1843–45 Grand Anicut remodelling stage after Cotton’s 1836–38 intervention. The stored event years are sortable approximations and the source observations carry the ranges.
- Allowed unknown dates, patrons, and coordinates in new records. New site coordinates are blank unless available in the original workbook.
- Kept treatise relationships thematic. The cited observations added to the catalogue use separate publication and evidence relations.
- Historical names and labels reflect their source records. Generated imagery is labeled as illustration in the interface and is separate from the evidence.

## Site research update

The revised seed has **700 rows**. The research adds 25 publications, 76 site observations, 18 structure observations, and three documented drainage records. All 36 original site pages have a cited overview and at least one further observation. Harappa, Kalibangan, and Rakhigarhi now have linked water structures.

- Added Bhojtal’s earth embankment, the Kolans River, the eleventh-century construction period, attributed patron, approximate catchment, and conservation context. The source register distinguishes Bhojtal from the wider two-lake Bhoj Wetland.
- Replaced terse or missing structure summaries for Lothal Dockyard, Veeranam Tank, Chola Gangam Tank, Mariamman Teppakulam, the Tughlaq restoration at Hauz Khas, and Bhojtal. The live importer preserves existing editor-written summaries.
- Recorded the debate about the purpose of the Lothal basin. The original date of Hauz Khas still has conflicting published attributions. No exact dates or measurements were assigned to individual drains where the cited sources did not establish them.

## Source corrections

The catalogue remains at **700 rows**. The revision adds seven publications, eleven cited observations, and a separate Vitthala Temple Pushkarani record. Related observations from the same structure and publication were combined with all their original sentences and citations retained.

- Set Bhandarej Baori's construction year to 1732 as reported by the Dausa district survey. The original patron remains unrecorded.
- Distinguished the Hampi Royal Enclosure stepped tank from the Vitthala Temple tank. The Royal Enclosure measurements and materials are attributed to the ASI record for STR-4. The 80 m square measurement from the Ambad example does not appear in either Hampi record.
- Recorded the southeast Bhadbhada outlet at Bhojtal. The census dates construction to 1965 and the separate research report dates gate installation to 1963. Their relationship to one another and to the original embankment is unresolved.
- Replaced point years for the two Hauz Khas stages with the date ranges reported by INTACH. The previously recorded competing date is retained as contested evidence.
- Added the Dholavira plan labels and the RGR-1 drain context at Rakhigarhi. Unmatched Kalibangan measurements and tentative epigraphic links remain pending.


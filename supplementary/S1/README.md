# Supplementary material S1 | Recounting votes in public financial records

CredReview v0.6.2 • Additional data outside the release archive • 27 December 2026
 
For v0.7.0, install the v0.7.0 wheel from dist/ and run the same two checks below. The recorded source data and original v0.6.2 references are unchanged.


## Question and design

Can the offline audit recompute a publicly reported majority when the disposition is withheld? How does the availability of individual votes affect that check? The two exercises below are separate from the 56 motions bundled with CredReview. Neither institution ran or endorsed this study. No private files were accessed.

| Source | Blocks | Named responses | Countable | Matched after unmasking | Always carried |
|---|---:|---:|---:|---:|---:|
| IBank minutes alone | 3 | 0 | 0/3 | undefined | undefined |
| IBank executed resolutions, same items | 3 | 15 | 3/3 | 3/3 | 3/3 |
| Bank of Japan minutes | 21 | 189 | 21/21 | 21/21 | 16/21 |

### Paired sources for infrastructure lending

We purposively selected three Infrastructure State Revolving Fund financing approvals from the California Infrastructure and Economic Development Bank (IBank). We paired board minutes with executed resolutions by meeting date and resolution number. The minutes report unanimous passage but give no per-motion tally. We retained the disposition, entered no ballots and left counts blank. We did not convert attendance, moving or seconding a motion, or the word unanimous into votes.

| Resolution | Date | Public borrower | USD ceiling | Minutes, vote page | Resolution, vote page | Recorded Y/N |
|---|---|---|---:|---:|---:|---|
| 25-08 | 2025-03-26 | Alta Irrigation District | 8,589,000 | 4 | 3 | 5/0 |
| 25-11 | 2025-07-23 | City of Del Mar | 11,000,000 | 3 | 3 | 5/0 |
| 25-13 | 2025-09-24 | City of Waterford | 1,500,000 | 5 | 3 | 5/0 |

The vote page of each signed resolution lists five affirmative votes with no names under opposition, absence or abstention. We encoded only those named responses. Inspect the rendered page because PDF text extraction can omit filled fields. The three resulting majorities matched the dispositions in the paired minutes. The sample comprises three decisions observed twice. Financing ceilings describe the authorizations and provide no evidence of actual disbursement. The three approvals alone cannot test recognition of failed motions.

Index: https://ibank.ca.gov/board/2025-board-meetings/

### Separate test with dissent and defeated proposals

The sample comprises the named “Votes for” / “Votes against” pairs in the published English minutes for the eight 2025 Bank of Japan monetary policy meetings. The meeting end date identifies each document. A pair constitutes one block, including when the same lists cover two proposals. Statements of unanimity without paired lists, repeated summaries and footnotes do not add blocks. We counted the joint presentation of Takata and Tamura proposals once in September and once in October. October includes three explicit lists of voting results in the Outlook Report discussion. Section suffixes .1, .2 and .3 specify the order of the lists within a section.

| End date | Blocks | Carried | Failed | Blocks with dissent |
|---|---:|---:|---:|---:|
| Jan 24 | 3 | 3 | 0 | 3 |
| Mar 19 | 1 | 1 | 0 | 0 |
| May 1 | 1 | 1 | 0 | 0 |
| Jun 17 | 3 | 2 | 1 | 2 |
| Jul 31 | 1 | 1 | 0 | 0 |
| Sep 19 | 4 | 3 | 1 | 2 |
| Oct 30 | 5 | 2 | 3 | 5 |
| Dec 19 | 3 | 3 | 0 | 0 |
| Total | 21 | 16 | 5 | 12 |

The published lists contain 141 affirmative and 48 negative responses. Labels come from the narrative disposition of each proposal. The five defeated blocks concern a bond-purchase plan, two jointly reported sets of alternatives on money market operations and two changes to the outlook text. These are monetary policy proceedings. None is a rejection of an individual loan. Repeated participants and within-meeting votes make the rows dependent.

Index: https://www.boj.or.jp/en/mopo/mpmsche_minu/minu_2025/

## Provenance and limits

The source register gives the original URLs and page or section for all 14 documents. CSVs contain derived factual entries. Member codes are uppercase surnames as displayed in public votes and unique within each block. No person-level inference is intended. The transcriptions used AI-assisted extraction and coding. A separate reviewer checked the specified entries against the original documents as described below. The software reads structured CSV files. It does not parse the publications. Masking protects the calculation from direct use of the reported label. It cannot remove a shared coding error or blind the person or system preparing the input.

A descriptive check of reported arithmetic cannot establish quorum, legal validity, operational adoption, credit quality, reviewer reliability, performance of dynamic weighting or the value of blockchain anchoring. The always-carried reference illustrates outcome imbalance. Any correct implementation of the same majority rule should agree on these data.

## Human cross-check of the additional samples

One former student of the author consulted the original public documents without prior access to the S1 coding or results. The form supplied the document links, item identifiers, page or section locators, subject descriptions and coding instructions. The reviewer recorded the published disposition, evidence format and, where listed, the names voting for and against each motion. The same reviewer revisited the eight discrepant records against the source documents. The second pass is a reconciliation by that reviewer. Only the first pass measures independent agreement.

The 27 document entries comprise three IBank minutes entries, three executed resolutions for the same items and 21 Bank of Japan voting blocks in eight meetings. The 14 documents describe 24 distinct decisions or grouped roll calls. This check covers the specified entries only. It cannot establish that every relevant item was selected. The 56 motions distributed with the software are outside its scope.

| Comparison with the unchanged S1 transcription | First pass | After source recheck |
|---|---:|---:|
| Reported disposition | 26/27 (96.3%) | 27/27 |
| Evidence format | 19/27 (70.4%) | 27/27 |
| All core fields, including named votes where present | 19/27 (70.4%) | 27/27 |
| S1 votes present with the same direction | 140/204 (68.6%) | 204/204 |
| Vote direction among names present in both files | 140/140 | 204/204 |

One first-pass result was unclear. It counts as a non-match. No disposition was reversed. Eight entries initially lacked entire lists of votes. These omissions accounted for 63 affirmative and one negative response. The reviewer recorded no additional voters or opposite directions. The 64 omissions cluster in eight lists. The 204 votes are not independent trials. Agreement after rechecking describes the reconciled files only.

### Differences resolved from the source documents

| Record | Source location | Votes recovered (Y/N) |
|---|---|---:|
| R-IB25-08 | Executed resolution 25-08, p. 3, signature page | 5/0 |
| R-IB25-13 | Executed resolution 25-13, p. 3. The initial note referred to Attachment B. The signed page also resolved the disposition as carried. | 5/0 |
| B-JP0617-VI.B.2 | June, VI.B, second list, chair's proposal | 8/1 |
| B-JP0731-V.A | July, V.A | 9/0 |
| B-JP0919-V.B | September, V.B | 9/0 |
| B-JP0919-V.C | September, V.C | 9/0 |
| B-JP1219-V.A | December, V.A | 9/0 |
| B-JP1219-V.B | December, V.B | 9/0 |

The reviewer identifier is omitted. The two review CSVs preserve the recorded fields from the supplied first and corrected forms. The single first-pass note is summarised in English. Prefixes M, R and B denote IBank minutes, IBank resolutions and Bank of Japan minutes. Remove the prefix and first hyphen to obtain the motion ID in the corresponding input folder. The source register gives the URLs. Y and N contain surnames separated by spaces or commas. A blank list under unquantified means that the reviewer did not record a tally. A blank side of a named list means no names were entered for that side. Full agreement requires the same disposition, evidence format and member-to-vote mapping, irrespective of name order or case. Notes are not scored.

Run `python review/check_review.py` from the S1 directory with Python 3.11 or later. It compares `review/first.csv` and `review/rechecked.csv` with the S1 inputs and checks the counts against `review/summary.csv`. It needs no additional packages. The original S1 inputs and recount results remain unchanged.

## Reproduction

1. Obtain the v0.6.2 release (https://doi.org/10.5281/zenodo.25677489 or https://github.com/SHELLY000/CredReview/tree/v0.6.2). In a fresh Python 3.11+ environment, install the supplied wheel from the project root using the release instructions. Example:

       python -m pip install -c requirements-tested.txt dist/credreview_workbench-0.6.2-py3-none-any.whl

2. From the directory containing this README, run the following command with a new output path:

       python reproduce.py my_run

3. Compare my_run/results.csv with reference/results.csv and inspect decisions.csv for individual results. The script invokes the unmodified command audit-minutes twice for each dataset. First it empties the reported field and reads the reconstructed column. It then runs on the labelled inputs and compares against a separate direct Y/N count in Python. For the paired cases it also checks the resolution recount against the outcome in the minutes. The script stops on a discrepancy with the expected counts. It does not download sources or validate the transcription against the originals.

The masked reports correctly show missing_result for named blocks. Only the separate scoring step restores the labels. For unquantified rows, no_counts means coverage is zero and agreement is undefined. The zero match count in the CSV has zero eligible rows. Reference outputs retain JSON and CSV only. Running locally also produces HTML.

Environment used for the check: CPython 3.12.16, Linux, installed v0.6.2 wheel. Wheel SHA-256: a9de9676ff70feb938349bdac3d73360abef197434f02463f22d27f61d3c917f.

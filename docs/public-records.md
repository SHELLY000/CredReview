# Public records used in the motion audit

The unit is a recorded motion or a single decision block. The 56 rows cover 27 government documents and four bodies, including procedure, policy, notices and financing. The selection deliberately contrasts reporting formats. It is not a random sample, a collection of 56 loans or a census of public lending. The observations are clustered in meetings. Dates are meeting dates. Links were consulted on 21 December 2026. The software ships a compact transcription of facts with source links, without reproducing the documents or member names in the CSVs.

## Selection and coding

- **EXIM**. Followed the US Export-Import Bank [meeting archive](https://www.exim.gov/news/meeting-minutes?page=2) and [continuation](https://www.exim.gov/news/meeting-minutes?page=3). The selected 2024 series comprised 27 entries, including cancellations on 8 August, 19 September and 12 December. The 24 remaining summaries produced 46 explicit Board Decision blocks with voter information. Both January 25 pages have separate URLs. Use the completed meeting summary, excluding the earlier agenda, certifications and approvals without an associated explicit vote block. Count the combined 1a/1b decision in X12 once. Record the required action of the summary. An approval to notify Congress is coded as a notice. “Transaction” covers a transaction decision, with no inference of payment. Categories are descriptive codes, not an agency classification.
- EXIM positions R1–R4 correspond to Lewis, Pryor, Bachus and Herrnstadt in that order. Record an explicit inability as U and abstention as A. An unmentioned position has no row and a dash in the test fixture. The 46 blocks include 27 unanimous 4–0 tallies, five 3–1 votes, twelve 3–0 votes with a position unlisted and two 3–0 votes with one explicit A or U. A pattern extraction from the decision text and manual coding agreed on the 46 vote vectors. Both used the same sources during this review. No independent double coding or inter-rater reliability estimate is claimed.
- **SD**. [South Dakota State Conservation Commission, 22 April 2020, p. 1](https://danr.sd.gov/Conservation/docs/Commission/approved/04-22-2020.pdf#page=1). Use the substitute motion to deny the Hughes revolving loan request. Nine named votes supported the substitute. The original $50,000 request has no separate recorded disposition in that passage. Do not give it a second tally.
- **UT**. [Utah Charter School Revolving Loan Committee, 23 April 2020, pp. 4–5](https://www.utah.gov/pmn/files/707471.pdf#page=4). Four motions in order cover three schools together, Advantage Arts, a denial for Vanguard and a conditional decision for Franklin Discovery. Unanimous passage without a numerical tally is retained as unquantified. No response is imputed from attendance.
- **WI**. [Manitowoc Finance Committee, 13 July 2021, p. 2, item 21-0644](https://manitowoc.org/Archive.aspx?ADID=7154#page=2). All five motions under the revolving loan fund policy item are retained. One lacked a second and another was withdrawn. WI02 and WI03 state five votes in one direction, exhausting the five-member attendance, so the other count is zero. Neither is assigned to individuals. WI03 is a failed cap motion. WI05 records five named ayes. SD and WI use R1 onwards in local roll-call order. Codes do not identify the same people across bodies.

These are 48 named decisions with 186 explicit responses (179 Y, 5 N, 1 A, 1 U), two count-only decisions (another 5 Y and 5 N), four decisions without counts and two motions without votes. A majority can be compared for 50. Forty-nine were carried. The sole failed motion concerns policy. Among the 53 recorded passages, two are motions to deny. Only one of the denials has a numerical tally. The high agreement is largely a property of this selected set. See [rules and artificial probes](minutes.md).

## Where a human should check the reference

| Key | Evidence in the summaries | Interpretation boundary |
|---|---|---|
| AP089416XX | X03-1, 8 February, and X05-4, 14 March. The February agenda names Bahrain, the minutes on the same page say Turkey, and the March summary says Bahrain. | Preserve both summary fields and flag the area difference. Do not infer a changed borrower or correct the record automatically. |
| AP089472XX | X11-1, 30 May, and X13-1, 18 July, both use congressional notification wording. A [July agency release](https://www.exim.gov/news/export-import-bank-united-states-board-directors-approves-historic-16-billion-rural-solar) describes approval of an Angola direct loan. | Flag the repeated action. The press release is additional context. It does not adjudicate the minute or identify a disbursement. |
| AP089536XX, AP099423XX, AP089490 | A notice precedes a transaction for the same coded area. See the agency releases on [Morocco](https://www.exim.gov/news/export-import-bank-united-states-board-directors-supports-more-1-billion-transactions), [Ethiopia](https://www.exim.gov/news/export-import-bank-united-states-board-directors-approves-more-300-million-transactions) and [Guyana](https://www.exim.gov/news/export-import-bank-united-states-board-directors-approves-more-526-million-for-guyanese-energy). | Same-publisher context for the projects. No new observations or independent outcome labels enter the count. |

## Document register

The complete [motion file](../src/credreview/examples/motions.csv) identifies the item within each document. [Individual responses](../src/credreview/examples/ballots.csv) join by motion_id. The [frozen regression fixture](../tests/fixtures/recorded_votes.csv) shares the same provenance. Output hashes identify the actual input bytes, not remote web content. Online pages and archive pagination can change. To repeat transcription, use the direct links below and record the version you saw.

| Body | Meeting | Primary source and motion identifiers |
|---|---|---|
| EXIM | 2024-01-25 | [X01-1, X01-2, X01-3](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-01-25-0) |
| EXIM | 2024-01-25 | [X02-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-01-25) |
| EXIM | 2024-02-08 | [X03-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-02-08) |
| EXIM | 2024-02-15 | [X04-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-02-15) |
| EXIM | 2024-03-14 | [X05-1, X05-2, X05-3, X05-4](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-03-14) |
| EXIM | 2024-03-21 | [X06-1, X06-2](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-03-21) |
| EXIM | 2024-04-04 | [X07-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-04-04) |
| EXIM | 2024-04-18 | [X08-1, X08-2, X08-3](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-04-18) |
| EXIM | 2024-05-09 | [X09-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-05-09) |
| EXIM | 2024-05-23 | [X10-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-05-23) |
| EXIM | 2024-05-30 | [X11-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-05-30) |
| EXIM | 2024-06-27 | [X12-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-06-27) |
| EXIM | 2024-07-18 | [X13-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-07-18-0) |
| EXIM | 2024-07-18 | [X14-1, X14-2](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-07-18) |
| EXIM | 2024-07-25 | [X15-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-07-25) |
| EXIM | 2024-08-15 | [X16-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-08-15) |
| EXIM | 2024-08-22 | [X17-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-08-22) |
| EXIM | 2024-08-29 | [X18-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-08-29) |
| EXIM | 2024-09-26 | [X19-1, X19-2, X19-3, X19-4, X19-5, X19-6](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-09-26) |
| EXIM | 2024-10-10 | [X20-1](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-10-10) |
| EXIM | 2024-11-14 | [X21-1, X21-2, X21-3](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-11-14) |
| EXIM | 2024-11-21 | [X22-1, X22-2, X22-3](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-11-21) |
| EXIM | 2024-12-19 | [X23-1, X23-2, X23-3](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-12-19) |
| EXIM | 2024-12-26 | [X24-1, X24-2, X24-3](https://www.exim.gov/news/minutes/board-meeting-minutes-2024-12-26) |
| SD | 2020-04-22 | [SD01](https://danr.sd.gov/Conservation/docs/Commission/approved/04-22-2020.pdf) |
| UT | 2020-04-23 | [UT01, UT02, UT03, UT04](https://www.utah.gov/pmn/files/707471.pdf) |
| WI | 2021-07-13 | [WI01, WI02, WI03, WI04, WI05](https://manitowoc.org/Archive.aspx?ADID=7154) |

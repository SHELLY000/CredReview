# South German Credit sample

The example includes a machine-readable six-column extract (a synthetic `row_id` plus five renamed source fields) of the **South German Credit** dataset (UCI Machine Learning Repository, 2019, DOI 10.24432/C5X89F), with correction documented by [Ulrike Grömping](https://www1.beuth-hochschule.de/FB_II/reports/Report-2019-004.pdf). The data repository distributes it under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The code in this distribution has a separate MIT licence. The original download is [the UCI dataset archive](https://archive.ics.uci.edu/static/public/522/south+german+credit.zip) (SHA-256 `0b40d40eb7321693d559e247a556f88a6cc8df8489c3cb2ae084db7592584551`).

The extract keeps all 1,000 rows in source order and gives them sequential synthetic IDs. It retains and renames `laufkont`, `laufzeit`, `hoehe`, `rate`, and `kredit`. It drops the remaining fields. The source labels `1` and `0` are described as good and bad credit risk. The source includes observed, granted loans from 1973–1975, with bad loans oversampled and amounts monotonically transformed. The extract is a historic workflow fixture. Panel votes, review findings, batches and selection rules in the example are generated for the example.

The extract is regenerated from the UCI archive by `scripts/extract_south_german.py`, which checks the archive's SHA-256 and the output's `bundled_csv_sha256` before accepting either. Run `python scripts/extract_south_german.py --output /tmp/south_german_subset.csv` (add `--archive /path/to/south+german+credit.zip` to skip the download) to reproduce `south_german_subset.csv` byte for byte.

The six rows in panel.csv are fictional software examples covered by the project's MIT licence. No South German Credit record was used to construct those rows.

# Coded public motions and votes

The motions.csv and ballots.csv tables contain transcribed facts and local codes from 24 US Export-Import Bank meeting summaries (2024) and selected South Dakota State Conservation Commission (22 April 2020), Utah Charter School Revolving Loan Committee (23 April 2020) and Manitowoc Finance Committee (13 July 2021) minutes. Each motion carries its own source URL and location. For coding decisions and interpretive limits see docs/public-records.md in the full distribution. The MIT licence for the software does not purport to license the original government documents. No original minutes or press releases are bundled. These data do not describe active applicants or a deployment of CredReview.

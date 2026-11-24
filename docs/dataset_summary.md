# HCRL Car-Hacking dataset: summary (Person B)

## 1. Source, citation, licence
- Source: Hacking and Countermeasure Research Lab (HCRL), Korea University. URL: ...
- Version / download date: ...
- Citation (copy it exactly from the official page; I recall it being a 2020 paper by Song, Woo and Kim in Vehicular Communications, but verify): ...
- Licence / terms of use: ... (quote the conditions, e.g. non-commercial or citation required)
- Data is not committed to Git (see .gitignore).

## 2. Inventory
(paste ml/results/inventory_summary.md)
Comparison with the official description: ... differences and explanation: ...

## 3. Normal traffic
- N distinct IDs; M periodic (CV < 0.1). Top IDs and periods: ...
- Frames per 100 ms: mean X, p1 Y, p99 Z (stable / not stable).
- Data bytes: constant / counter / sensor-like ... (figure: ml/results/figures/normal_gap_hist.png)
- The unknown '000' field in the attack-free file: always 000 / other values ...

## 4. Attacks
| Attack | Bursts | Burst length | Injected ID(s) | Injection rate | Effect on normal frames | Detectability |
(one row each, then 1 or 2 figures per attack from ml/results/figures)

## 5. Loader pitfalls found
- The flag shifts left when DLC < 8; recovered as last non-empty value; verified on N rows.
- Attack-free file has a different text format (regex parser), no R/T flag, extra field.
- Excel corrupts the files; use text editor or pandas.
- (add your own: header lines, malformed rows, counts)

## 6. Proposed window labelling rule
Window length ..., rule ..., resulting attack share per file ..., reasons and consequences ...

## 7. Limits of HCRL for our bench
(the conclusions from Step 2.9)
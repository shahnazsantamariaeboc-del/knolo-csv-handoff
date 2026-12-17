# Balanced totals can hide a changed record

The dispatch desk approves four rows before transfer. The receiving desk gets a second CSV. Both files contain six units worth 1.740 in the agreed currency. Is the second file safe to use?

## Check the pairing

Use the independently approved `expected.json` as the reference for this exercise. Compare every field of each record in order, including the two note columns. R1 should have a blank arrival note. R2 should say `Hold upright`. In `swapped.csv`, the two arrival notes have traded places. The SKU counts, the quantity, the value and even the separate collection of values in each column are unchanged. A worker on the dock would still apply the instruction to the wrong parcel.

Hold this delivery. Report R1 and R2 with the field name `arrival_note`. Never fix such a mismatch by sorting the two note columns separately. Recover the correct file from the sender.

## Check the arithmetic without rounding

Units are positive integers with at most six digits. Unit prices have one to nine digits before the point and exactly three after it. Use ASCII digits and forbid extra leading zeros in both numeric fields. A price below one begins with a single zero. The SKU keeps all its zeros.

Compute amounts in thousandths of a currency unit. R1 and R2 each contribute 2 × 125, R3 contributes 1 × 1230, and R4 contributes 1 × 10. The sum is 1740 thousandths. Keep the three decimal places. Rounding a unit price to cents before multiplying changes the result.

## Make one decision for the file

Release only if the header, shape, types, ordered row values and totals all match the approved reference, and a local CSV rewrite parses back to the same values. Otherwise hold the entire delivery. Equivalent CSV quoting is acceptable.

The four distinct arrival notes can be rearranged 24 ways. All 24 preserve the totals. Only the original assignment passes the record comparison. The accompanying test checks every arrangement.

A Knolo receipt can establish which guidance was retrieved. The local comparison establishes whether this particular file passes. Neither establishes that the sender supplied accurate information or that the reference was independently protected.

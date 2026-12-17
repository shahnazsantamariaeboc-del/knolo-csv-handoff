# Twin note columns

A dispatch desk exports a delivery list. A receiving desk needs to keep its own note beside the sender's note. Both columns arrive with the label `note`. The question is whether each note stays attached to the right parcel.

## Freeze the meaning before reading data

For this example the two desks agreed on the following header, in this exact order.

```csv
sku,units,unit_price,note,note
```

Read the header as a list and compare the entire list with the agreement. Only then give the fourth field the internal name `dispatch_note` and the fifth field `arrival_note`. With a single dictionary entry per label, the second note would silently replace the first. A set of labels would also miss a lost column.

This is a specific exception for a known pair of duplicate labels. Hold a file with a renamed field, a third note or a reordered header. For a new supplier, obtain the positional mapping first. The text of the header alone cannot tell you if the two note columns have traded places.

## Give every row a place

Keep records in arrival order. Count the first data record as R1. The SKU is a string of ASCII digits. `0007` and `007` name different products. Even the same product may occur several times on one delivery. In the sample, R1 and R2 have the same SKU, units and price, yet they carry different instructions.

Keep a sequence of rows. A lookup by SKU may point to a list of positions. It must never discard an earlier occurrence. This contract assumes a fixed order through the handoff. If a real export is allowed to reorder parcels, add a stable line identifier at dispatch and agree on its meaning before comparing files.

## Preserve the evidence

Keep the original file and a separately approved record of what the sender meant. A CSV rewrite can change quoting while preserving every cell. Archive the bytes separately if an exact replica matters. The receiver can reconstruct the agreed cells from the checked sequence, including both notes. The receiver cannot infer lost information from a damaged export alone.

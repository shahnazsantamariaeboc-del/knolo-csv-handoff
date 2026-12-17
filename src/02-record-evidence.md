# Missing cell versus empty cell

A receiving clerk sees a blank arrival note on R1. Should the shipment be held? Inspect the parsed field count before converting any values.

## One record can occupy two lines

The example uses UTF-8 without a byte order mark, commas between fields and double quotes around fields that contain commas, quotes or newlines. A doubled quote inside a quoted field represents one literal quote. Open the file with newline translation disabled and feed the stream to a CSV reader in strict mode.

Here is R1 from `delivery.csv`. The visible line break is part of the dispatch note.

```csv
0007,2,0.125,"Gate 4,
ask for ""Lin""",
```

The final comma supplies the fifth cell. R1 spans physical lines 2 and 3 because the header occupies line 1. R2 starts on line 4. Splitting on newlines would invent another record.

## Three outcomes for the last field

- An empty fifth cell means the clerk intentionally left the note blank. Both a trailing comma and a quoted empty string encode this value. Preserve it as the empty string.
- The reserved two-character value `\N` means no reading was available. Carry it as JSON null. Quoting the marker does not turn it into ordinary text, so this format cannot represent a literal note equal to the marker.
- A four-cell row has no fifth field. Hold the whole file. Report the record number and physical line span. Never invent a blank or a null to complete it.

In `short.csv`, R1 ends immediately after the closing quote. The last comma has disappeared. R1 therefore has four fields and must be held, even though a table viewer might display the same blank space for both files. A sixth field also fails the contract.

## Keep comparisons honest

Preserve whitespace and line breaks inside notes. Do not trim a space into a blank. A blank physical line outside a quoted field is a malformed record here. An empty note and an unavailable note are both acceptable only where the sender's approved record specifies that exact value.

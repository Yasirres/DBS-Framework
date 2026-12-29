# Tabular input and reconciliation

Load for tabular work only. Specify the input schema, every grouping field,
quoting, normalization, duplicate handling, units, output and failure modes.
Copy the relevant contract into standalone instructions. Do not require this
reference at runtime.

## CSV

- Use a CSV parser. Never split fields manually on commas. Accept an optional
  leading UTF-8 BOM, quoted commas, escaped quotes and quoted newlines.
- Count physical lines from 1 including the header. Record each record's
  starting line. Ignore empty lines at EOF, but never discard an empty field
  inside a record. Treat a blank record between rows according to the contract.
- Specify trimming and case handling. Preserve case and zero groups by default.
  Never infer a missing currency. Keep units and currencies separate.
- Account for every record exactly once. Reconcile exact decimal sums of valid
  rows with the sum of group totals. Recompute examples from the given fields.
  Withhold totals on structural failure or failed reconciliation.
- On mixed input report valid subtotals, grand total, partial status and rejected
  line numbers unless the task explicitly requires another policy.

## Reference example

For the local item,qty benchmark, use the independent
[quantity reference](../scripts/guards.py) after observing the answer. Reject
missing, malformed or negative quantities individually. A missing label, wrong
column count or interior blank record fails the structure.

~~~csv
item,qty
" Box, blue ",0.25
"Box, blue",0.75
box,0
Bag,-1
~~~

Expected partial result. Box, blue sums to 1 and box to 0. Total 1, rejected
line 5. A final blank line does not change these values.

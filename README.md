# receipt-parser

A small Python CLI for reading Ethereum-style transaction receipts from a JSON export. It prints the gas used and log count for each receipt and can show only failed transactions.

Run it with a local export:

```sh
python receipt_parse.py examples/receipts.json --failed-only
```

The input can be a single receipt object, an array, or an object with a `receipts` key. Receipts use `transactionHash`, `status`, `gasUsed`, and `logs` fields.

Run the tests with `python -m unittest discover -s tests`.

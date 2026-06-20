import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from receipt_parse import (
    ReceiptError,
    ReceiptSummary,
    format_receipt,
    load_receipts,
    main,
    parse_receipt,
    receipt_to_dict,
    select_receipts,
)

SAMPLE_RECEIPTS = [
    {
        'transactionHash': '0xaaa',
        'status': '0x1',
        'gasUsed': '0x5208',
        'logs': [{'index': 0}],
    },
    {
        'transactionHash': '0xbbb',
        'status': '0x0',
        'gasUsed': '0x1f4',
        'logs': [],
    },
]


class ParseReceiptTests(unittest.TestCase):
    def test_parses_hex_fields(self):
        summary = parse_receipt(SAMPLE_RECEIPTS[0])
        self.assertEqual(summary.tx_hash, '0xaaa')
        self.assertTrue(summary.status)
        self.assertEqual(summary.gas_used, 21000)
        self.assertEqual(summary.log_count, 1)

    def test_accepts_integer_gas(self):
        summary = parse_receipt({
            'transactionHash': '0xccc',
            'status': True,
            'gasUsed': 42,
            'logs': None,
        })
        self.assertEqual(summary.gas_used, 42)
        self.assertEqual(summary.log_count, 0)

    def test_accepts_snake_case_hash(self):
        summary = parse_receipt({
            'transaction_hash': '0xddd',
            'status': 0,
            'gas_used': 7,
            'logs': [],
        })
        self.assertFalse(summary.status)
        self.assertEqual(summary.gas_used, 7)

    def test_rejects_missing_hash(self):
        with self.assertRaises(ReceiptError):
            parse_receipt({'status': '0x1', 'gasUsed': '0x1', 'logs': []})

    def test_rejects_bad_status(self):
        with self.assertRaises(ReceiptError):
            parse_receipt({
                'transactionHash': '0xeee',
                'status': 'maybe',
                'gasUsed': '0x1',
                'logs': [],
            })

    def test_rejects_non_list_logs(self):
        with self.assertRaises(ReceiptError):
            parse_receipt({
                'transactionHash': '0xfff',
                'status': '0x1',
                'gasUsed': '0x1',
                'logs': 'not-a-list',
            })


class LoadReceiptsTests(unittest.TestCase):
    def _write_temp(self, payload):
        handle = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        with handle:
            json.dump(payload, handle)
        return Path(handle.name)

    def test_loads_array(self):
        path = self._write_temp(SAMPLE_RECEIPTS)
        self.assertEqual(len(load_receipts(path)), 2)

    def test_loads_wrapped_object(self):
        path = self._write_temp({'receipts': SAMPLE_RECEIPTS})
        self.assertEqual(len(load_receipts(path)), 2)

    def test_loads_single_object(self):
        path = self._write_temp(SAMPLE_RECEIPTS[0])
        self.assertEqual(len(load_receipts(path)), 1)

    def test_reports_invalid_json(self):
        handle = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        with handle:
            handle.write('{broken')
        with self.assertRaises(ReceiptError):
            load_receipts(Path(handle.name))


class SelectionAndFormatTests(unittest.TestCase):
    def setUp(self):
        self.receipts = [parse_receipt(item) for item in SAMPLE_RECEIPTS]

    def test_failed_only_keeps_failures(self):
        selected = select_receipts(self.receipts, failed_only=True)
        self.assertEqual([item.tx_hash for item in selected], ['0xbbb'])

    def test_default_keeps_all(self):
        self.assertEqual(len(select_receipts(self.receipts)), 2)

    def test_format_line(self):
        line = format_receipt(self.receipts[0])
        self.assertEqual(line, '0xaaa status=ok gas=21000 logs=1')

    def test_receipt_to_dict(self):
        payload = receipt_to_dict(self.receipts[1])
        self.assertEqual(payload['status'], '0x0')
        self.assertEqual(payload['gasUsed'], 500)
        self.assertEqual(payload['logCount'], 0)


class CliTests(unittest.TestCase):
    def _write_temp(self, payload):
        handle = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        with handle:
            json.dump(payload, handle)
        return Path(handle.name)

    def test_cli_prints_lines(self):
        path = self._write_temp(SAMPLE_RECEIPTS)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([str(path)])
        self.assertEqual(code, 0)
        self.assertIn('0xaaa status=ok', stdout.getvalue())

    def test_cli_failed_only(self):
        path = self._write_temp(SAMPLE_RECEIPTS)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([str(path), '--failed-only'])
        self.assertEqual(code, 0)
        self.assertNotIn('0xaaa', stdout.getvalue())
        self.assertIn('0xbbb status=failed', stdout.getvalue())

    def test_cli_json_output(self):
        path = self._write_temp(SAMPLE_RECEIPTS)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([str(path), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload[0]['transactionHash'], '0xaaa')
        self.assertEqual(payload[1]['status'], '0x0')

    def test_cli_missing_file(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main(['/definitely/not/here.json'])
        self.assertEqual(code, 2)
        self.assertIn('error:', stderr.getvalue())

    def test_cli_invalid_receipt(self):
        path = self._write_temp({'transactionHash': '0xabc'})
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main([str(path)])
        self.assertEqual(code, 2)
        self.assertIn('error:', stderr.getvalue())


if __name__ == '__main__':
    unittest.main()

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from receipt_parse import main


class JsonOutputTests(unittest.TestCase):
    def test_json_flag_serializes_summary_fields(self):
        handle = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        with handle:
            json.dump({
                'transactionHash': '0xabc',
                'status': '0x0',
                'gasUsed': '0x2a',
                'logs': [{'index': 0}],
            }, handle)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([handle.name, '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload[0]['transactionHash'], '0xabc')
        self.assertEqual(payload[0]['status'], '0x0')
        self.assertEqual(payload[0]['gasUsed'], 42)
        self.assertEqual(payload[0]['logCount'], 1)


if __name__ == '__main__':
    unittest.main()

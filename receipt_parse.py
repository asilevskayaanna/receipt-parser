#!/usr/bin/env python3
'''Parse Ethereum-style transaction receipts from JSON exports.

The module accepts a single receipt object, a list of receipts, or an object
with a ``receipts`` key. It prints one line per receipt by default and can
filter to failed transactions.
'''

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence


class ReceiptError(ValueError):
    '''Raised when receipt data cannot be parsed.'''


@dataclass(frozen=True)
class ReceiptSummary:
    '''A small, printable summary of one transaction receipt.'''

    tx_hash: str
    status: bool
    gas_used: int
    log_count: int


def _hex_to_int(value: Any, field: str) -> int:
    '''Convert a JSON number or 0x-prefixed string to an integer.'''
    if isinstance(value, bool):
        raise ReceiptError(f'{field} must be a number, not a boolean')
    if isinstance(value, int):
        if value < 0:
            raise ReceiptError(f'{field} must not be negative')
        return value
    if not isinstance(value, str) or not value.startswith('0x'):
        raise ReceiptError(f'{field} must be an integer or 0x-prefixed string')
    try:
        parsed = int(value, 16)
    except ValueError as exc:
        raise ReceiptError(f'{field} is not valid hexadecimal') from exc
    if parsed < 0:
        raise ReceiptError(f'{field} must not be negative')
    return parsed


def _parse_status(value: Any) -> bool:
    '''Return True for success and False for failure.'''
    if isinstance(value, bool):
        return value
    if value in (1, '1', '0x1'):
        return True
    if value in (0, '0', '0x0'):
        return False
    raise ReceiptError('status must be 0x0, 0x1, 0, 1, true, or false')


def parse_receipt(raw: Any, index: int = 0) -> ReceiptSummary:
    '''Parse one receipt mapping into a ReceiptSummary.'''
    if not isinstance(raw, dict):
        raise ReceiptError(f'receipt {index} must be an object')
    tx_hash = raw.get('transactionHash') or raw.get('transaction_hash')
    if tx_hash is None:
        tx_hash = raw.get('hash')
    if not isinstance(tx_hash, str) or not tx_hash.strip():
        raise ReceiptError(f'receipt {index} is missing a transaction hash')
    gas_value = raw.get('gasUsed', raw.get('gas_used'))
    if gas_value is None:
        raise ReceiptError(f'receipt {index} is missing gasUsed')
    logs = raw.get('logs', [])
    if logs is None:
        logs = []
    if not isinstance(logs, list):
        raise ReceiptError(f'receipt {index} logs must be an array')
    return ReceiptSummary(
        tx_hash=tx_hash,
        status=_parse_status(raw.get('status')),
        gas_used=_hex_to_int(gas_value, 'gasUsed'),
        log_count=len(logs),
    )


def load_receipts(path: Path) -> list[ReceiptSummary]:
    '''Load receipts from a JSON file on disk.'''
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise ReceiptError(f'cannot read {path}: {exc}') from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f'invalid JSON in {path}: {exc}') from exc
    if isinstance(data, dict) and 'receipts' in data:
        data = data['receipts']
    elif isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ReceiptError('receipt file must contain an object or an array')
    return [parse_receipt(item, index) for index, item in enumerate(data)]


def select_receipts(
    receipts: Sequence[ReceiptSummary], failed_only: bool = False
) -> list[ReceiptSummary]:
    '''Filter receipts, keeping failed ones when requested.'''
    if failed_only:
        return [receipt for receipt in receipts if not receipt.status]
    return list(receipts)


def format_receipt(receipt: ReceiptSummary) -> str:
    '''Format one summary as a stable single line.'''
    state = 'ok' if receipt.status else 'failed'
    return (
        f'{receipt.tx_hash} status={state} '
        f'gas={receipt.gas_used} logs={receipt.log_count}'
    )


def receipt_to_dict(receipt: ReceiptSummary) -> dict[str, Any]:
    '''Convert a summary to a JSON-serializable mapping.'''
    return {
        'transactionHash': receipt.tx_hash,
        'status': '0x1' if receipt.status else '0x0',
        'gasUsed': receipt.gas_used,
        'logCount': receipt.log_count,
    }


def build_parser() -> argparse.ArgumentParser:
    '''Build the command-line parser.'''
    parser = argparse.ArgumentParser(
        prog='receipt',
        description='Print gas used and log counts from transaction receipts.',
    )
    parser.add_argument('receipts', type=Path, help='JSON file with receipts')
    parser.add_argument(
        '--failed-only',
        action='store_true',
        help='show only receipts with a failed status',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        dest='as_json',
        help='print summaries as JSON',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    '''Run the receipt CLI and return an exit code.'''
    args = build_parser().parse_args(argv)
    try:
        receipts = load_receipts(args.receipts)
    except ReceiptError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    selected = select_receipts(receipts, failed_only=args.failed_only)
    if args.as_json:
        payload = [receipt_to_dict(receipt) for receipt in selected]
        print(json.dumps(payload, indent=2))
        return 0
    if not selected:
        print('no receipts matched', file=sys.stderr)
        return 0
    for receipt in selected:
        print(format_receipt(receipt))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

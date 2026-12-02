"""Batch auditing interface."""
import argparse
import json
import sys
from pathlib import Path

from .config import load_policy
from .engine import process
from .store import ReceiptStore

REQUIRED_FIELDS = ('tenant', 'id', 'status', 'method', 'attempt')
ACTION_KEYS = ('ack', 'retry', 'dead_letter', 'duplicate', 'invalid')


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        description='Batch auditing interface: a JSONL filter over delivery events.'
    )
    parser.add_argument('--policies', required=True,
                        help='Path to the policies directory (defaults.json + tenants/)')
    parser.add_argument('--now-ms', required=True, type=int,
                        help='Unix epoch milliseconds (UTC)')
    parser.add_argument('--summary', default=None, metavar='PATH',
                        help='Optional path to write a JSON audit summary')
    return parser.parse_args(argv)


def _reject_constant(value):
    # Strict JSON: reject NaN/Infinity/-Infinity.
    raise ValueError(f'invalid JSON constant: {value}')


def main(argv=None):
    args = _parse_args(argv)
    policies_root = Path(args.policies)
    store = ReceiptStore()
    policies = {}
    actions = {k: 0 for k in ACTION_KEYS}
    tenants = {}

    for line_no, line in enumerate(sys.stdin.read().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line, parse_constant=_reject_constant)
            if not isinstance(record, dict):
                raise ValueError('record must be a JSON object')
            for key in REQUIRED_FIELDS:
                if key not in record or record[key] is None:
                    raise ValueError('missing required field')
            tenant = record['tenant']
            if not isinstance(tenant, str) or not tenant.strip():
                raise ValueError('tenant must be a nonempty string')
            if tenant not in policies:
                policies[tenant] = load_policy(policies_root, tenant)
            result = process(record, policies[tenant], store, args.now_ms)
            audit = policies[tenant].get('audit')
            owner = audit.get('owner') if isinstance(audit, dict) else None
            actions[result['action']] += 1
            tenant_actions = tenants.setdefault(tenant, {k: 0 for k in ACTION_KEYS})
            tenant_actions[result['action']] += 1
            sys.stdout.write(json.dumps({**result, 'line': line_no, 'owner': owner}) + '\n')
        except Exception:
            actions['invalid'] += 1
            sys.stdout.write(json.dumps({'action': 'invalid', 'line': line_no,
                                         'reason': 'invalid_record'}) + '\n')

    if args.summary is not None:
        summary = {'actions': dict(actions), 'tenants': tenants}
        with open(args.summary, 'w', encoding='utf-8') as fh:
            json.dump(summary, fh, indent=2)
    return 0


if __name__ == '__main__':
    sys.exit(main())

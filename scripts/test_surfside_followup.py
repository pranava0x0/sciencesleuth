"""Synthetic inputs only. No PDF or network access."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import date
from hashlib import sha256
from io import StringIO
import json
import re
import unittest
from unittest.mock import patch

import surfside_followup as f

s = f.base


def row(key, month=6, day=1, value=101):
    return s.Row('synthetic', key, date(2024, month, day), value, 'fixture', 'Regular', False)


def reverse(p, month=9):
    return replace(p, when=date(2024, month, 1), amount=-p.amount)


class Cohort(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c = self.trio = tuple(row(k) for k in 'abc')

    def test_later_positives_never_enter(self):
        extra = [row(k, 9) for k in 'xyz']
        self.assertIs(f.follow(self.trio, [extra, []]), True)
        self.assertIs(f.follow(self.trio, [extra + [reverse(self.a)], []]), False)

    def test_only_frozen_members_reach_followup_matching(self):
        others = [row(k, value=v) for k, v in zip('xyz', (301, 302, 303))]
        summer = [*self.trio, *others]
        with patch.object(s, 'matches', wraps=s.matches) as compare:
            self.assertIs(f.follow(summer, [[reverse(p) for p in others], []]), True)
            self.assertEqual(len(compare.call_args_list), 1 + len(f.LATER))
            for call in compare.call_args_list[1:]:
                self.assertEqual(set(call.args[0]), set(self.trio))
                self.assertFalse(call.args[1])

    def test_shrink_without_disappearing_at_either_cutoff(self):
        for batches in ([[reverse(self.a)], []], [[], [reverse(self.a, 10)]]):
            self.assertIs(f.follow(self.trio, batches), False)
            self.assertIs(f.follow(self.trio[:2], batches), False)

    def test_require_all_fields(self):
        for field in [dict(bank='other'), dict(number='other'), dict(vendor='other'), dict(amount=-102)]:
            neg = replace(reverse(self.a), **field)
            self.assertIs(f.follow(self.trio, [[neg], []]), True)

    def test_reuse_rejected_across_cutoffs(self):
        for summer, sep, oct_rows in [
                ([*self.trio, reverse(self.a, 8)], [reverse(self.a)], []),
                (self.trio, [reverse(self.a)], [reverse(self.a, 10)]),
                (self.trio, [row('a', 9)], [])]:
            with self.assertRaises(ValueError):
                f.follow(summer, [sep, oct_rows])

    def test_nonoverlap_and_boundaries(self):
        self.assertEqual(f.SUMMER, (0, 1, 3))
        for batches in [[], [[]], [[row('x', 8, 31)], []], [[row('x', 10)], []],
                        [[], [row('x', 9, 30)]], [[], [row('x', 10, 25)]]]:
            with self.assertRaises(ValueError):
                f.follow(self.trio, batches)
        with self.assertRaises(ValueError):
            f.follow([row('x', 8, 31)], [[], []])
        self.assertTrue(f.follow(self.trio, [[row('y', 9, 1), row('z', 9, 30)], [row('w', 10, 24)]]))
        first, second = f.LATER
        with patch.object(f, 'LATER', (first, (*second[:2], first[3], second[3]))):
            with self.assertRaises(ValueError):
                f.follow(self.trio, [[], []])


class PublicBoundary(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads(f.RECEIPT.read_bytes())

    def test_exact_public_projection(self):
        self.assertEqual(f.validate(self.saved), {
            'summer_through': '2024-08-30', 'groups': 25, 'checks': 66,
            'reports': [{'through': '2024-09-30', 'rows': 159},
                        {'through': '2024-10-24', 'rows': 135}],
            'membership_unchanged': True})

    def test_no_additional_fields_at_any_level(self):
        for obj in [self.saved, *self.saved['reports']]:
            for key in ('details', 'count', 'amount', 'identifier', 'summary', 'breakdown'):
                obj[key] = 0
                with self.assertRaises(ValueError):
                    f.validate(self.saved)
                del obj[key]
            for key in list(obj):
                value = obj.pop(key)
                with self.assertRaises(ValueError):
                    f.validate(self.saved)
                obj[key] = value

    def test_wrong_types_dates_and_verdict_fail_closed(self):
        for key, value in [('groups', 25.0), ('checks', 65), ('membership_unchanged', 1),
                           ('membership_unchanged', False), ('reports', self.saved['reports'][::-1])]:
            with self.assertRaises(ValueError):
                f.validate({**self.saved, key: value})
        self.saved['reports'][0]['rows'] += 1
        with self.assertRaises(ValueError):
            f.validate(self.saved)

    def test_noncanonical_json_rejected_before_fetch(self):
        raw = f.RECEIPT.read_bytes()
        for bad in [b'{' + b'"groups":25,' + raw[1:], raw + b' ', b'{}', b'invalid']:
            with patch.object(f, 'RECEIPT') as path, patch.object(s, 'fetch') as fetch:
                path.read_bytes.return_value = bad
                with self.assertRaises(SystemExit):
                    f.cli(['--live'])
                fetch.assert_not_called()

    def test_cli_only_emits_fixed_status(self):
        with patch.object(f, 'analyze', return_value=self.saved), redirect_stdout(StringIO()) as out:
            f.cli(['--live'])
        self.assertEqual(out.getvalue(), 'Fixed cohort verified against both readers and printed summaries.\n')
        with patch.object(f, 'analyze', side_effect=ValueError('private fixture')), \
                redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            with self.assertRaises(SystemExit) as failure:
                f.cli(['--live'])
            self.assertEqual(str(failure.exception), 'Follow-up verification failed. Diagnostics withheld.')
            self.assertEqual(out.getvalue() + err.getvalue(), '')

    def replay_fixture(self, mode):
        # Complete synthetic reports with a fixed cohort and varying unrelated rows.
        summer = tuple(row(str(i), value=500 + i % 25) for i in range(66))
        other = tuple(row('x' + str(i), value=900 + i) for i in range(12))
        summer += other
        source = dict(reports=[{}] * len(s.FILES),
                      sample=dict(net_cents=s.total(summer), **s.screen(summer)))
        inputs, positions, lines = [], [], []
        for spec, size in zip(f.LATER, (159, 135)):
            name, _, start, end = spec
            raw = name.encode()
            inputs.append((name, sha256(raw).hexdigest(), start, end))
            data = tuple(row(f'p{start.month}-{i}', start.month) for i in range(size))
            if mode == 'unrelated' and start == f.LATER[0][2]:
                data = tuple(reverse(p) for p in other) + data[len(other):]
            plus = [r for r in data if r.amount > 0]
            minus = [r for r in data if r.amount < 0]
            summary = [(len(part), s.total(part)) for part in (plus, [], minus, [], [], data)]
            if mode == 'summary':
                summary[-1] = (size, 0)
            positions.append(data)
            lines.append((data[::-1] if mode == 'reader' else data, (start, end), summary, 4))
        with patch.object(f, 'LATER', inputs), patch.object(f, 'baseline', return_value=source), \
                patch.object(s, 'fetch', side_effect=lambda name: b'bad' if mode == 'pin' else name.encode()), \
                patch.object(s, 'parse', side_effect=[(summer, {}), ((), {}), ((), {})]), \
                patch.object(s, 'by_position', side_effect=positions), patch.object(s, 'by_line', side_effect=lines):
            return f.analyze()

    def test_unrelated_rows_cannot_change_public_output(self):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            for mode in ('baseline', 'unrelated'):
                self.assertEqual(self.replay_fixture(mode), self.saved)
            self.assertEqual(out.getvalue() + err.getvalue(), '')

    def test_reject_source_reader_and_total_drift(self):
        for mode in ('pin', 'reader', 'summary'):
            with self.assertRaises(ValueError):
                self.replay_fixture(mode)

    def test_public_prose(self):
        page = (s.ROOT / 'docs/surfside.html').read_text().split('Did later reversals', 1)[1].split('</details>', 1)[0]
        note = s.RECEIPT.with_suffix('.md').read_text().split('## Follow-up through', 1)[1]
        for text in (page, note):
            for phrase in ('August 31', 'September 30', 'October 24', '66 checks', '25 groups',
                           '159 rows', '135', 'surfside-followup.json'):
                self.assertIn(phrase, text)
            self.assertNotRegex(text, r'(?i)\$|mailto:|tel:|@|\.pdf\b|\bjuly\b|\bnegative\w*\b|\bmatched\b')
            self.assertLessEqual(set(re.findall(r'\b\d+\b', text)),
                                 {'25', '66', '30', '31', '24', '159', '135', '2024', '2026', '26', '256'})


if __name__ == '__main__':
    unittest.main()

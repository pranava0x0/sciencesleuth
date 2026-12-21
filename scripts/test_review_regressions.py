"""Failure-path regressions from the review of PRs 1–6. Offline, standard library only."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dc_vendor_profiles as vendors
import dc_orders_by_contract_fetch as orders
import dc_contract_council_fetch as council
import dc_million_line as million
import run_detectors as runner
import kepler_two_more as kepler
import site_privacy as privacy
from detectors import common

ROOT = Path(__file__).resolve().parents[1]


def response(body):
    return io.StringIO(json.dumps(body))


def order(oid=1):
    return dict(OBJECT_ID=oid, PONUMBER=f'PO{oid}', STATUS='Ordered',
                CONTRACTNUMBER='CW1234', SUPPLIER='Example LLC', POTOTAL=990100,
                FISCALYEAR='2022', AGENCY_ACRONYM='DGS', AGENCY_NAME='Services',
                POTITLE='Equipment', COMMODITYCODE='1', COMMODITYNAME='Equipment',
                ORDEREDDATE=1641229200000, AGENCYCODE='1')


class Acquisition(unittest.TestCase):
    def test_vendor_failed_pages_preserve_snapshot(self):
        for pages in ([{'error': {'code': 500}}],
                      [{'features': [{'attributes': order()}], 'exceededTransferLimit': True},
                       {'error': {'code': 500}}],
                      [{}], [{'features': [], 'exceededTransferLimit': True}]):
            with self.subTest(pages=pages), tempfile.TemporaryDirectory() as tmp:
                ev = Path(tmp)
                config = {'key': 'example', 'order_supplier_like': ['EXAMPLE%'],
                          'contract_supplier_regex': ['EXAMPLE']}
                (ev / 'vendors.json').write_text(json.dumps({'vendors': [config]}))
                (ev / 'example').mkdir()
                saved = ev / 'example/orders.json'
                saved.write_text('previous complete evidence')
                with patch.object(vendors, 'EV', ev), patch.object(vendors, 'get', side_effect=[[]] + pages):
                    with self.assertRaises(RuntimeError):
                        vendors.fetch(None)
                self.assertEqual(saved.read_text(), 'previous complete evidence')

    def test_vendor_short_continuing_page_is_not_truncated(self):
        pages = [{'features': [{'attributes': order(1)}], 'exceededTransferLimit': True},
                 {'features': [{'attributes': order(2)}], 'exceededTransferLimit': False}]
        with patch.object(vendors, 'get', side_effect=pages) as get:
            data = vendors.fetch_orders({'order_supplier_like': ['EXAMPLE%']})
        self.assertEqual([r['object_id'] for r in data['rows']], [1, 2])
        self.assertIn('resultOffset=1', get.call_args_list[1].args[0])

    def test_contract_failure_preserves_vendor_order_contract_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            ev = Path(tmp)
            (ev / 'vendors.json').write_text(json.dumps({'vendors': [{'key': 'example'}]}))
            (ev / 'example').mkdir()
            paths = [ev / 'example/orders.json', ev / 'example/contracts.json']
            for p in paths:
                p.write_text('old paired snapshot')
            with patch.object(vendors, 'EV', ev), patch.object(vendors, 'get', return_value=[]), \
                 patch.object(vendors, 'fetch_orders', return_value={'rows': []}), \
                 patch.object(vendors, 'fetch_contracts', side_effect=RuntimeError('unavailable')):
                with self.assertRaises(RuntimeError):
                    vendors.fetch(None)
            self.assertEqual([p.read_text() for p in paths], ['old paired snapshot'] * 2)

    def test_orders_failed_pages_preserve_snapshot(self):
        for pages in ([{'error': {'code': 500}}],
                      [{'features': [{'attributes': order()}]}, {'error': {'code': 500}}],
                      [{}], [{'features': [], 'exceededTransferLimit': True}]):
            with self.subTest(pages=pages), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / 'orders.json'
                out.write_text('previous complete evidence')
                with patch.object(orders, 'OUT', out), \
                     patch.object(orders.urllib.request, 'urlopen', side_effect=[response(p) for p in pages]):
                    with self.assertRaises(RuntimeError):
                        orders.main()
                self.assertEqual(out.read_text(), 'previous complete evidence')

    def test_grouped_fetch_rejects_missing_features(self):
        query = common.Query(layer='https://example.test', where='1=1', fields=['n'],
                             stats=[('count', '*', 'n')])
        with patch.object(common.urllib.request, 'urlopen', return_value=response({})):
            with self.assertRaises(RuntimeError):
                common.fetch(query)

    def test_real_empty_order_response_can_replace_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'orders.json'
            with patch.object(orders, 'OUT', out), \
                 patch.object(orders.urllib.request, 'urlopen', return_value=response({'features': []})):
                orders.main()
            self.assertEqual(json.loads(out.read_text())['orders_kept'], 0)


class CouncilMatching(unittest.TestCase):
    def test_freeze_rejects_longer_identifiers_and_accepts_highlighted_exact_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw, ev = root / 'raw', root / 'evidence'
            (raw / 'million').mkdir(parents=True)
            for year in range(2022, 2026):
                (raw / f'dc-all-{year}.json').write_text(json.dumps([order()] if year == 2022 else []))
            m = raw / 'million'
            (m / 'supplier-payments-samu-foundation--dba-samu-first-response.json').write_text('{"results":[]}')
            hits = []
            for number, title, excerpt in (
                ('wrong-long', 'Contract CW12345', ''),
                ('wrong-prefix', 'Contract XCW1234', ''),
                ('right', 'Contract CW1234 approved', ''),
                ('highlight', 'Award', 'Contract <b>CW12</b>34 approved'),
                ('spaced', 'Award', 'Contract CW12 34 approved')):
                hits.append(dict(legislationNumber=number, title=title, introductionDate='2026-01-01',
                                 documentHighlightValues=[{'item3': [excerpt]}]))
            (m / 'limsc-cw1234.json').write_text(json.dumps({'searchResults': {'results': hits}}))
            for name in ('samu-foundation', 'migrant-services', 'humane-rescue-alliance'):
                (m / f'lims-{name}-0.json').write_text('{"searchResults":{"results":[]}}')
            (m / 'lims-samu-first-response-1.json').write_text(json.dumps({'searchResults': {'results': [
                dict(legislationNumber='B1', actNumber='A1', introductionDate='2023-01-01',
                     documentHighlightValues=[{'item3': ['context']}]) ]}}))
            (m / 'manifest.json').write_text('{"retrieved_utc":"2026-01-01"}')
            with patch.object(million, 'RAW', raw), patch.object(million, 'EVID', ev):
                million.freeze()
            result = json.loads((ev / 'council.json').read_text())
            self.assertEqual({h['number'] for h in result['by_contract']['CW1234']},
                             {'right', 'highlight', 'spaced'})

    def test_refresh_rechecks_negative_results_and_keeps_old_vendor_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'council.json'
            out.write_text(json.dumps({'by_contract': {'CW1234': [], 'CW9999': []},
                                       'vendor_of': {'CW9999': 'OLDER VENDOR'}, 'by_vendor': {'EXAMPLE': []}}))
            hit = dict(legislationNumber='CA1', title='Approval of CW1234', introductionDate='2026-12-21')
            def search(model, text, docs=False):
                return [hit] if text == 'CW1234' else []
            with patch.object(council, 'OUT', out), patch.object(council, 'wanted', return_value={'CW1234': 'Example LLC'}), \
                 patch.object(council, 'call', return_value={}), patch.object(council, 'search', side_effect=search) as requests:
                council.main()
            result = json.loads(out.read_text())
            self.assertEqual(result['by_contract']['CW1234'][0]['number'], 'CA1')
            self.assertEqual(result['vendor_of']['CW9999'], 'OLDER VENDOR')
            self.assertIn('EXAMPLE', [c.args[1] for c in requests.call_args_list])


class DetectorPublication(unittest.TestCase):
    def test_failed_rerun_preserves_existing_latest_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            folder = out / '2026-01-01'
            folder.mkdir()
            (out / 'latest.json').write_text('{"run_date":"2026-01-01"}')
            for name in ('first.json', 'second.json', 'index.json'):
                (folder / name).write_text('old complete result')
            before = {p: p.read_bytes() for p in out.rglob('*.json')}
            mods = [SimpleNamespace(NAME=n, CATEGORY='test', QUESTION='test') for n in ('first', 'second')]
            success = {'result': {'summary': 'changed'}, 'name': 'first'}
            with patch.object(runner, 'OUT', out), patch.object(runner, 'ALL', mods), \
                 patch.object(runner, 'run', side_effect=[success, RuntimeError('second detector failed')]):
                with self.assertRaises(RuntimeError):
                    runner.main([])
            self.assertEqual(before, {p: p.read_bytes() for p in out.rglob('*.json')})


class KeplerMissingMeasurements(unittest.TestCase):
    def test_empty_phase_scan_is_unavailable(self):
        events = [dict(cycle=i, quarter=i, depth=100, error=10) for i in range(4)]
        primary = dict(depth=100, error=5, z=20, events=events)
        lightcurve = SimpleNamespace(phase=lambda p, *a, **kw: primary if p == 0 else None,
                                     combine=lambda rows: (100, 10))
        archive = dict(koi_period='10', koi_time0bk='0', koi_duration='2',
                       koi_depth='100', koi_depth_err1='5')
        with patch.object(kepler, 'Lightcurve', return_value=lightcurve), patch.object(kepler, 'folded', return_value=[]):
            result, _ = kepler.lc_analysis('fixture', archive, {}, [], {})
        self.assertEqual(result['secondary_scan']['phases'], 0)
        self.assertIsNone(result['secondary_scan']['robust_z_scatter'])
        self.assertIsNone(result['secondary_scan']['max_z'])

    def test_nonpositive_depth_is_uncertain_and_status_renders(self):
        for depth in (-1, 0, None, float('nan'), float('inf')):
            with self.subTest(depth=depth):
                v = kepler.verdict({'recovered': False, 'depth': depth}, {'usable': False},
                                   {'koi_srad': '1', 'koi_dicco_msky': '0', 'koi_dicco_msky_err': '1'}, {})
                self.assertEqual(v['status'], 'cannot_tell')
                self.assertIsNone(v['implied_radius_earth'])
                self.assertIn('cannot tell', kepler.status_text({'verdict': v}))
                self.assertNotIn('no secondary dip at phase 0.5', v['passed'])

    def test_page_handles_unavailable_secondary_measurements(self):
        data = json.loads((ROOT / 'docs/data/kepler-two-more.json').read_text())
        for t in data['targets'].values():
            t['lightcurve']['secondary'] = []
            t['lightcurve']['secondary_scan'].update(phases=0, robust_z_scatter=None,
                                                     max_z=None, max_z_phase=None)
            t['verdict'] = kepler.verdict(t['lightcurve'], t['pixels'], t['archive'], t['dv'])
        self.assertIn('Not measured', kepler.page(data))


class PrivacyCoverage(unittest.TestCase):
    def test_numbered_and_uppercase_streets(self):
        for value in ('123 4th Street NW', '123 MAIN STREET NW'):
            with self.subTest(value=value):
                self.assertEqual(privacy.scrub(value), '[address not shown]')
        self.assertEqual(privacy.scrub('LEASE WITH JBC/1300 FIRST STREET, LLC'), 'LEASE WITH JBC/[address not shown], LLC')
        for value in ('In 2017 Superior Court ruled', 'KIC 7300182', 'D.C. Code 1-204.51',
                      'A $165,000 ethics fine went to court', 'Phase 4 13th Street Roadway',
                      'Contract 2018-20 with St. Elizabeths I LP',
                      'CONTRACT FOR OPTION YEAR 2 WITH COATES AND LANE ENTERPRISES', '12 orders on the way', '2 cases went to court'):
            self.assertEqual(privacy.scrub(value), value)

    def test_served_svg_is_checked_and_scrubbed(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp)
            figure = docs / 'figure.svg'
            figure.write_text('<svg><text>202-555-0100; 123 Main Street NW</text></svg>')
            with patch.object(privacy, 'DOCS', docs):
                self.assertEqual(privacy.main(check=True), 1)
                privacy.main()
                self.assertEqual(privacy.main(check=True), 0)
            self.assertNotIn('202-555-0100', figure.read_text())


if __name__ == '__main__':
    unittest.main()

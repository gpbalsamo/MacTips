"""Offline tests for collect_results.py.

    python3 -m unittest scripts/test_collect_results.py
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_results as c  # noqa: E402

CTEST_LOG = """\
 1/4 Test #239: ecland_test_insitu_US-Ha1_1991-1996_dp .........   Passed   66.05 sec
 2/4 Test #240: ecland_test_2D_EU-001_20220101-20220102_dp .....***Failed   12.50 sec
 3/4 Test #246: ecland_ifsbench_v1_EU_forward_dp ...............***Not Run (Disabled)   0.00 sec
 4/4 Test #247: ecland_ifsbench_2d_gl_t21_cmf_dp ...............***Timeout 1800.01 sec
"""
TIME_LOG = """\
\tPercent of CPU this job got: 122%
\tElapsed (wall clock) time (h:mm:ss or m:ss): 10:52.85
\tMaximum resident set size (kbytes): 412360
\tFile system inputs: 836352
\tFile system outputs: 682400
"""


class CtestTests(unittest.TestCase):
    def test_every_status_is_parsed(self):
        recs = c.ctest_records(CTEST_LOG, 'abc123', 'h', '2026-12-13')
        self.assertEqual([r['result'] for r in recs], ['PASS', 'FAIL', 'NOT_RUN', 'FAIL'])
        self.assertEqual(recs[0]['wall_s'], 66.05)
        self.assertTrue(all(r['config']['commit'] == 'abc123' for r in recs))

    def test_time_log_goes_to_one_summary_record(self):
        recs = c.ctest_records(CTEST_LOG, 'abc123', 'h', '2026-12-13', TIME_LOG)
        self.assertEqual(len(recs), 5)
        self.assertTrue(all(r['metrics'] == {} for r in recs[:4]))
        run = recs[-1]
        self.assertEqual(run['result'], 'MEASURE')
        self.assertEqual(run['wall_s'], 652.85)
        self.assertEqual(run['metrics'], {'cpu_util_pct': 122, 'peak_rss_mb': 402.7,
                                          'io_read_mb': 428.2, 'io_write_mb': 349.4})

    def test_hours_in_elapsed_time(self):
        self.assertEqual(c.parse_time_log(
            '\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:02:03\n')['run_wall_s'], 3723.0)

    def test_log_without_results_is_an_error(self):
        with tempfile.NamedTemporaryFile('w', suffix='.log', delete=False) as fh:
            fh.write('nothing here\n')
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            rc = c.main(['ctest', fh.name, '--commit', 'x'])
        self.assertEqual(rc, 1)
        self.assertIn('no ctest result lines', err.getvalue())


class TableTests(unittest.TestCase):
    def write(self, lines):
        fh = tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False)
        fh.write('\n'.join(json.dumps(x) if isinstance(x, dict) else x for x in lines) + '\n')
        fh.close()
        return fh.name

    def test_agent_and_speed_lines_are_normalised(self):
        path = self.write([
            {'task': 't1', 'model': 'm', 'mode': 'fixed', 'repeat': 1,
             'status': 'PASS', 'runtime_seconds': 3.0, 'steps': 2},
            {'task': 't1', 'model': 'm', 'mode': 'fixed', 'repeat': 2,
             'status': 'FAIL', 'runtime_seconds': 5.0, 'steps': 4},
            {'model': 'm', 'gen_tok_s': 90.1, 'prompt_tok_s': 2000.0,
             'load_s': 9.3, 'processor': '100% GPU'},
        ])
        recs, skipped = c.load([path], 'h')
        self.assertEqual(skipped, 0)
        self.assertEqual([r['suite'] for r in recs], ['llm-agent', 'llm-agent', 'llm-speed'])
        self.assertEqual(recs[0]['date_source'], 'file mtime')
        tables = {s: rows for s, _, rows in c.summary_rows(recs)}
        self.assertEqual(tables['llm-agent'][0][4:], ['1/2', '4.0'])
        self.assertEqual(tables['llm-speed'][0][-1], '90.1')

    def test_unrecognised_lines_are_reported_and_strict_fails(self):
        path = self.write([{'something': 'else'}, 'not json'])
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            rc = c.main(['table', path, '--strict'])
        self.assertEqual(rc, 1)
        self.assertEqual(err.getvalue().count('skipped unrecognised line'), 2)
        self.assertIn('2 unrecognised lines skipped', err.getvalue())

    def test_records_already_in_shared_format_pass_through(self):
        rec = {'suite': 'ecland-ctest', 'case': 'x', 'host': 'h', 'date': '2026-12-13',
               'config': {'commit': 'c'}, 'wall_s': 1.0, 'result': 'PASS', 'metrics': {}}
        recs, _ = c.load([self.write([rec])], 'other')
        self.assertEqual(recs[0]['host'], 'h')


if __name__ == '__main__':
    unittest.main()

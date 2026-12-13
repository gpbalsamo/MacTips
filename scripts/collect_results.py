#!/usr/bin/env python3
"""collect_results.py — one result format for every MacTips benchmark.

Physical-model tests, LLM speed sweeps and LLM agent runs are written by
different tools. This script maps them onto one record format (docs/12 §4)
and prints one summary table per suite.

Usage:
  # convert a ctest log (optionally with /usr/bin/time -v output) to records
  collect_results.py ctest CTEST_LOG --commit 87021f4 [--time-log TIME_LOG]
                     [--host NAME] [--date YYYY-MM-DD] [--note TEXT] >> results.jsonl

  # normalise and summarise any mix of result files
  collect_results.py table FILE... [--format md|csv|jsonl] [--host NAME]

Record format (one JSON object per line):
  suite      ecland-ctest | llm-agent | llm-speed | ...
  case       test, task or prompt name
  host       machine name
  date       YYYY-MM-DD (date_source says where it came from)
  config     dict of settings that define the run (model, mode, commit, ...)
  wall_s     wall-clock seconds, or null
  result     PASS | FAIL | NOT_RUN | MEASURE (a measurement, no pass/fail)
  metrics    dict of measured numbers; anything not measured is absent
  validator  what decided result (never a model)
  source     file the record came from

Nothing is estimated: a value that was not measured is left out. Lines that
cannot be recognised are counted and reported on stderr, never dropped
silently. Standard library only; reads files, writes stdout.
"""
import argparse
import csv
import datetime as dt
import json
import re
import socket
import statistics
import sys
from pathlib import Path

CTEST_LINE = re.compile(
    r'Test +#\d+: (?P<case>\S+) \.*\s*'
    r'(?P<status>Passed|\*\*\*Failed|\*\*\*Timeout|\*\*\*Not Run(?: \(Disabled\))?|\*\*\*Exception[^0-9]*)'
    r'\s+(?P<secs>[\d.]+) sec')
TIME_FIELDS = {
    'Maximum resident set size (kbytes)': ('peak_rss_mb', lambda v: round(int(v) / 1024, 1)),
    'Percent of CPU this job got': ('cpu_util_pct', lambda v: int(v.rstrip('%'))),
    'File system inputs': ('io_read_mb', lambda v: round(int(v) * 512 / 1e6, 1)),
    'File system outputs': ('io_write_mb', lambda v: round(int(v) * 512 / 1e6, 1)),
}


def ctest_status(raw):
    if raw == 'Passed':
        return 'PASS'
    if raw.startswith('***Not Run'):
        return 'NOT_RUN'
    return 'FAIL'


def parse_time_log(text):
    """Whole-run figures from `/usr/bin/time -v` (they cover all tests together)."""
    out = {}
    for line in text.splitlines():
        key, _, val = line.strip().partition(': ')
        if key in TIME_FIELDS and val:
            name, conv = TIME_FIELDS[key]
            out[name] = conv(val.strip())
        elif key.startswith('Elapsed (wall clock) time') and val:
            parts = [float(p) for p in val.strip().split(':')]
            secs = 0.0
            for p in parts:
                secs = secs * 60 + p
            out['run_wall_s'] = round(secs, 2)
    return out


def ctest_records(log_text, commit, host, date, time_text=None, note=None, source=''):
    records = []
    for m in CTEST_LINE.finditer(log_text):
        cfg = {'commit': commit}
        if note:
            cfg['note'] = note
        records.append({
            'suite': 'ecland-ctest', 'case': m['case'], 'host': host, 'date': date,
            'date_source': 'given', 'config': cfg, 'wall_s': float(m['secs']),
            'result': ctest_status(m['status']), 'metrics': {},
            'validator': "ctest comparison with the shipped control files at the tests' own tolerances",
            'source': source})
    if records and time_text:
        # Whole-run numbers are attached to a separate summary record, not
        # spread over the individual tests (they were not measured per test).
        run = parse_time_log(time_text)
        records.append({
            'suite': 'ecland-ctest', 'case': '(whole run)', 'host': host, 'date': date,
            'date_source': 'given', 'config': {'commit': commit, **({'note': note} if note else {})},
            'wall_s': run.pop('run_wall_s', None), 'result': 'MEASURE', 'metrics': run,
            'validator': '/usr/bin/time -v', 'source': source})
    return records


def file_date(path):
    return dt.date.fromtimestamp(Path(path).stat().st_mtime).isoformat()


def normalise(rec, path, host):
    """Map one input line to the shared format; None if not recognised."""
    if 'suite' in rec and 'result' in rec:
        rec.setdefault('source', str(path))
        return rec
    base = {'host': host, 'date': file_date(path), 'date_source': 'file mtime',
            'source': str(path)}
    if 'task' in rec and 'status' in rec and 'model' in rec:
        cfg = {'model': rec['model'], 'mode': rec.get('mode', 'free'),
               'rules_in_prompt': rec.get('rules_in_prompt', False)}
        metrics = {k: rec[k] for k in ('steps',) if k in rec}
        if 'required_escalation' in rec:
            metrics['required_escalation'] = rec['required_escalation']
        return {**base, 'suite': 'llm-agent', 'case': rec['task'], 'config': cfg,
                'wall_s': rec.get('runtime_seconds'), 'result': rec['status'],
                'metrics': metrics, 'repeat': rec.get('repeat'),
                'validator': 'benchmark_ollama_agent.py task validator'}
    if 'gen_tok_s' in rec and 'model' in rec:
        metrics = {k: rec[k] for k in ('load_s', 'prompt_tok_s', 'gen_tok_s', 'gen_tokens',
                                       'processor', 'loaded_size') if k in rec}
        return {**base, 'suite': 'llm-speed', 'case': 'ecland-150-words',
                'config': {'model': rec['model']}, 'wall_s': None, 'result': 'MEASURE',
                'metrics': metrics, 'validator': 'none (speed measurement)'}
    return None


def load(paths, host):
    records, skipped = [], 0
    for p in paths:
        with open(p, encoding='utf-8') as fh:
            for n, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = normalise(json.loads(line), p, host)
                except json.JSONDecodeError:
                    rec = None
                if rec is None:
                    skipped += 1
                    print(f'skipped unrecognised line {p}:{n}', file=sys.stderr)
                else:
                    records.append(rec)
    return records, skipped


def fmt(x, nd=1):
    if x is None:
        return '—'
    if isinstance(x, float):
        return f'{x:.{nd}f}'
    return str(x)


def summary_rows(records):
    """Yield (suite, header, rows) for each suite present."""
    by_suite = {}
    for r in records:
        by_suite.setdefault(r['suite'], []).append(r)

    if 'ecland-ctest' in by_suite:
        rows = []
        for r in by_suite['ecland-ctest']:
            m = r.get('metrics', {})
            extra = ', '.join(f'{k}={v}' for k, v in m.items())
            rows.append([r['date'], r['host'], r['config'].get('commit'), r['case'],
                         r['result'], fmt(r['wall_s']), extra])
        yield ('ecland-ctest', ['date', 'host', 'commit', 'test', 'result', 'wall s', 'whole-run metrics'], rows)

    if 'llm-speed' in by_suite:
        rows = []
        recs = sorted(by_suite['llm-speed'], key=lambda r: -(r['metrics'].get('gen_tok_s') or 0))
        for r in recs:
            m = r['metrics']
            rows.append([r['date'], r['host'], r['config']['model'], m.get('processor', '—'),
                         fmt(m.get('load_s')), fmt(m.get('prompt_tok_s')), fmt(m.get('gen_tok_s'))])
        yield ('llm-speed', ['date', 'host', 'model', 'processor', 'load s', 'prompt tok/s', 'gen tok/s'], rows)

    if 'llm-agent' in by_suite:
        groups = {}
        for r in by_suite['llm-agent']:
            c = r['config']
            key = (r['source'], c['model'], c['mode'], bool(c.get('rules_in_prompt')))
            groups.setdefault(key, []).append(r)
        rows = []
        for (src, model, mode, rules), rs in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0])):
            passed = sum(r['result'] == 'PASS' for r in rs)
            times = [r['wall_s'] for r in rs if r['wall_s'] is not None]
            rows.append([Path(src).name, model, mode, 'yes' if rules else 'no',
                         f'{passed}/{len(rs)}', fmt(statistics.median(times)) if times else '—'])
        yield ('llm-agent', ['file', 'model', 'mode', 'rules', 'passed', 'median s/run'], rows)

    for suite in sorted(set(by_suite) - {'ecland-ctest', 'llm-speed', 'llm-agent'}):
        rows = [[r['date'], r['host'], r['case'], r['result'], fmt(r.get('wall_s'))] for r in by_suite[suite]]
        yield (suite, ['date', 'host', 'case', 'result', 'wall s'], rows)


def cmd_table(args):
    records, skipped = load(args.files, args.host)
    if args.format == 'jsonl':
        for r in records:
            print(json.dumps(r))
    elif args.format == 'csv':
        w = csv.writer(sys.stdout)
        for suite, header, rows in summary_rows(records):
            w.writerow(['suite'] + header)
            for row in rows:
                w.writerow([suite] + row)
    else:
        for suite, header, rows in summary_rows(records):
            print(f'### {suite}\n')
            print('| ' + ' | '.join(header) + ' |')
            print('|' + '|'.join('---' for _ in header) + '|')
            for row in rows:
                print('| ' + ' | '.join(str(c) for c in row) + ' |')
            print()
    print(f'{len(records)} records, {skipped} unrecognised lines skipped', file=sys.stderr)
    return 1 if skipped and args.strict else 0


def cmd_ctest(args):
    text = Path(args.log).read_text(encoding='utf-8', errors='replace')
    ttext = Path(args.time_log).read_text(encoding='utf-8', errors='replace') if args.time_log else None
    recs = ctest_records(text, args.commit, args.host, args.date, ttext, args.note, str(args.log))
    if not recs:
        print(f'no ctest result lines found in {args.log}', file=sys.stderr)
        return 1
    for r in recs:
        print(json.dumps(r))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    default_host = socket.gethostname().split('.')[0].lower()

    c = sub.add_parser('ctest', help='convert a ctest log to records')
    c.add_argument('log')
    c.add_argument('--commit', required=True)
    c.add_argument('--time-log')
    c.add_argument('--host', default=default_host)
    c.add_argument('--date', default=dt.date.today().isoformat())
    c.add_argument('--note')
    c.set_defaults(func=cmd_ctest)

    t = sub.add_parser('table', help='normalise and summarise result files')
    t.add_argument('files', nargs='+')
    t.add_argument('--format', choices=['md', 'csv', 'jsonl'], default='md')
    t.add_argument('--host', default=default_host, help='host for files that do not record one')
    t.add_argument('--strict', action='store_true', help='exit 1 if any line is unrecognised')
    t.set_defaults(func=cmd_table)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())

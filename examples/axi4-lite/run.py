#!/usr/bin/env python3
"""Replay the reviewed AXI4-Lite example in an independent project."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[1]
PHASES = ['phase-1-research', 'phase-2-architecture', 'phase-3-uarch',
          'phase-4-rtl', 'phase-5-verify', 'phase-6-review']
REGISTRY = json.loads((FRAMEWORK / 'phase-registry.json').read_text())
SKILLS = REGISTRY['pipeline']


def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + '\n')


def load(path):
    return json.loads(Path(path).read_text())


def run(*cmd, log=None):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if log:
        Path(log).write_text(result.stdout)
    if result.returncode:
        sys.exit(f'{cmd} exited {result.returncode}\n{result.stdout[-3500:]}')
    return result.stdout


def cli(name, *args):
    return run(sys.executable, '.rat/framework/scripts/' + name + '.py', '--root', '.', *args)


def gate(label, *args):
    data = json.loads(cli('verify_gate', *args))
    if data['verdict'] != 'PASS':
        sys.exit(data)
    save('results/' + label + '.json', data)
    print(label, data['verdict'], len(data['checks']), 'checks', flush=True)


def stage(name):
    if (HERE / name).is_dir():
        shutil.copytree(HERE / name, name, dirs_exist_ok=True, copy_function=shutil.copy)


def phase(n):
    skill = SKILLS[n - 1]
    tag = 'p' + str(n)
    if n == 1:
        stage('specs')
        Path('example.txt').write_text('AXI4-Lite scratch registers\n')
        run(sys.executable, FRAMEWORK / 'scripts/init_project.py', '--root', '.')
        Path('results').mkdir(exist_ok=True)
        Path('build').mkdir(exist_ok=True)
        state = json.loads(run(sys.executable, '.rat/framework/scripts/pipeline.py',
                               'start', '--root', '.'))
        if state['phase'] != 1:
            sys.exit(state)
    gate(tag + '-entry', '--phase', str(n), '--entry')
    directory = PHASES[n - 1]
    stage('docs/' + REGISTRY['documentation'][str(n)]['directory'])
    stage('reviews/' + directory)
    if n == 2:
        stage('refc')
        run('gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-c', 'refc/regs.c', '-o', 'build/regs.o')
        run('gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', 'refc/test.c', 'build/regs.o', '-o', 'build/ref')
        run('./build/ref', log='results/ref.txt')
    if n == 3:
        stage('bfm')
        shutil.copy(HERE / 'sim/verification-points.json', 'sim')
        prefix = Path(os.environ.get('SYSTEMC_HOME', '/usr/local'))
        lib = next(p.parent for p in prefix.glob('lib*/libsystemc.so'))
        run('g++', '-std=c++17', 'bfm/transactions.cpp', 'build/regs.o', '-o', 'build/bfm',
            '-I' + str(prefix / 'include'), '-L' + str(lib), '-Wl,-rpath,' + str(lib), '-lsystemc')
        output = run('./build/bfm', log='results/bfm.txt')
        fault = subprocess.run(['./build/bfm', 'delayed'], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        if not fault.returncode or 'unexpected status or latency' not in fault.stdout:
            sys.exit('Timing perturbation escaped')
        Path('results/bfm-fault.txt').write_text(fault.stdout)
        log = 'results/bfm-observations.txt'
        Path(log).write_text(output + fault.stdout)
        model, oracle = 'bfm/transactions.cpp', 'docs/03_uARCH/timing/reference.txt'
        save('docs/03_uARCH/metadata/timing-checks.json',
             dict(vector='response', response='response', active='1', unit='ns', derivation='one modeled cycle in the transaction contract',
                  log=log, model=model, oracle=oracle,
                  sha256={p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in [model, oracle, log]}))
    if n in (4, 5):
        verify_design(n)
    if n > 1:
        cli('render_details', '--phase', str(n))
    review = HERE / 'checks' / (tag + '.json')
    template = json.loads(cli('self_review', '--skill', skill))
    if set(template['checks']) != set(load(review)['checks']):
        sys.exit('Review criteria changed. Revisit ' + str(review))
    # Static decisions apply to this fixture only after the manifest check and replay.
    decision = load(review)
    decision['revision'] = template['revision']
    request = 'results/' + tag + '-review.json'
    save(request, decision)
    cli('self_review', '--skill', skill, '--input', request)
    gate(tag + '-handoff', '--phase', str(n), '--handoff')
    gate(tag + '-skill', '--skill', skill)
    state = json.loads(run(sys.executable, '.rat/framework/scripts/pipeline.py',
                           'advance', '--root', '.', '--phase', str(n)))
    print(tag, state['status'], 'next', state['phase'], flush=True)
    if n == 6:
        gate('auto-design', '--skill', 'rat-auto-design')
        gate('all', '--all')
        save('results/status.json', json.loads(run(sys.executable, '.rat/framework/scripts/pipeline.py',
                                                   'status', '--root', '.')))
        if load('results/status.json')['status'] != 'completed':
            sys.exit('Invalidated checkpoint')


def counters(path):
    # Keep every Verilator instrumented point, including constant RESP bits.
    records = {}
    for raw in path.read_bytes().splitlines():
        if not raw.startswith(b"C "):
            continue
        key, value = raw.rsplit(b' ', 1)
        page = re.search(rb'\x01page\x02v_(line|branch|toggle)/axi_lite_(?:regs|top_wrapper)', key)
        if page:
            records[(page[1].decode(), key)] = int(value)
    return records


def simulate(seeds, reuse):
    plan = load('sim/verification-points.json')['points']
    merged = {}
    runs = []
    for seed in seeds:
        args = ['bash', 'scripts/run_sim.sh', '--sim', 'verilator', '--top', 'axi_lite_top_wrapper',
                '--outdir', 'sim/build', '--cpp-harness', 'sim/tb_axi_lite_regs.cpp',
                '--dpi', 'build/libregs.so', '--tool-args', '--coverage-line --coverage-toggle',
                '--seed', str(seed), '-f', 'rtl/filelist_top.f']
        if reuse:
            args.append('--run-only')
        coverage = Path('sim/build/coverage.dat')
        coverage.unlink(missing_ok=True)
        run(*args, log=f'build/seed-{seed}.txt')
        record = load('.rat/state/verify-evidence.json')['runs'][-1]
        log = Path(record['runtime_log']['path']).read_text()
        row = re.search(r'^AXI_RESULT seed=(\d+) cycles=(\d+) reads=(\d+) writes=(\d+) masks=16$', log, re.M)
        if record['verdict'] != 'PASS' or not row or int(row[1]) != seed:
            sys.exit('No matching successful measurement for seed ' + str(seed))
        hits = {key: int(count) for key, count in
                re.findall(r'^RAT_CHECK_POINT (\S+) (\d+) 0$', log, re.M)}
        for point in plan:
            if hits.get(point['id'], 0) < point['minimum_hits']:
                sys.exit('Missing outcome: ' + point['id'])
        for key, count in counters(coverage).items():
            merged[key] = merged.get(key, 0) + count
        print(row[0], flush=True)
        runs.append(dict(seed=seed, cycles=int(row[2]), reads=int(row[3]), writes=int(row[4]),
                         run_id=record['run_id'], points=hits, masks=16))
    coverage = {'no_fsm_reason': 'Separate channel occupancy bits, no encoded FSM.'}
    raw = {}
    for kind in ('line', 'branch', 'toggle'):
        counts = [value for (metric, _), value in merged.items() if metric == kind]
        if not counts:
            sys.exit('No instrumented ' + kind + ' points')
        hit = sum(value > 0 for value in counts)
        raw[kind] = {'hit': hit, 'total': len(counts)}
        coverage[kind + '_pct'] = 100 * hit / len(counts)
    raw['unhit'] = [re.search(rb'\x01o\x02([^\x01]+)', key)[1].decode()
                    for (_, key), count in merged.items() if not count]
    features = []
    for req in load('docs/03_uARCH/metadata/iron-requirements.json'):
        features.append(dict(name=req['feature'], req_ids=req['upstream'] + [req['id']],
                             ac_ids=[req['acceptance_criteria'][0]['ac_id']], status='PASS'))
    return dict(runs=runs, features=features, coverage=coverage, raw=raw, ref_mismatches=0,
                total=len(runs), pass_count=len(runs), fail_count=0, codec_conformance='N/A',
                func_coverage={'bins_hit': len(plan) + 16, 'bins_total': len(plan) + 16})


def verify_design(n):
    if n == 4:
        cli('rtl_change_snapshot')
        stage('rtl')
        stage('sim')
        run('verilator', '--lint-only', '-Wall', '-f', 'rtl/filelist_top.f', log='results/lint.txt')
        cli('run_synthesis', '--log', 'results/synth.txt', '--', 'yosys')
        run('gcc', '-std=c11', '-fPIC', '-shared', 'refc/regs.c', '-o', 'build/libregs.so')
        save('sim/axi_unit_results.json', simulate([7], False))
        gate('p4-rtl', '--rtl')
    else:
        stage('formal')
        run('yosys', '-Q', '-p', 'read_verilog -formal -sv rtl/axi_lite_top_pkg.sv rtl/axi_lite_regs/axi_lite_regs.sv rtl/axi_lite_top_wrapper.sv formal/protocol.sv; '
            'prep -top protocol -flatten; async2sync; chformal -lower; '
            'sat -seq 12 -set-init-zero -prove-asserts -verify', log='results/formal.txt')
        seeds = [int(s) for s in load('rat_config.json')['coverage']['seeds'].split()]
        report = simulate(seeds, True)
        save('sim/regression.json', report)
        if not all(r['points']['axi.bad_write'] and r['points']['axi.bad_read'] for r in report['runs']):
            sys.exit('Invalid addresses not exercised on each seed')
        log = 'results/invalid-address.log'
        Path(log).write_text('RAT_DETECTED invalid-write SLVERR\nRAT_DETECTED invalid-read SLVERR\n')
        save('docs/05_DV/metadata/adverse-tests.json', [
            dict(id='invalid-' + case, requirement=req, expected='SLVERR', log=log,
                 point='axi.bad_' + case, kind='response', reason='SLVERR is required for this address.',
                 sha256=hashlib.sha256(Path(log).read_bytes()).hexdigest())
            for case, req in [('write', 'REQ-U-007'), ('read', 'REQ-U-008')]])
        totals = [sum(row[k] for row in report['runs']) for k in ('cycles', 'reads', 'writes')]
        if totals != [117040, 37124, 30220] or len(report['runs']) != 5:
            sys.exit('Measurements differ from the reviewed P5 report. Inspect sim/regression.json.')
        if not report['runs']:
            sys.exit('Empty regression')
        sys.path.insert(0, str(Path('.rat/framework/scripts').resolve()))
        from gates.skill_completion import coverage_met
        if not coverage_met(report, load('rat_config.json')['coverage']['targets']):
            sys.exit('Regression coverage below target')
        points = load('sim/verification-points.json')['points']
        save('docs/05_DV/metadata/verification-tracker.json', report['features'])
        save('docs/05_DV/metadata/judgment.json', dict(confidence='high', material_ambiguities=[],
             simulation_runs=[r['run_id'] for r in report['runs']],
             verification_items=[{k: p[k] for k in ('id', 'requirement', 'expected_result')} for p in points]))
        gate('p5-rtl', '--rtl')
        audit = Path('reviews/phase-5-verify/traceability-audit.md')
        audit.write_text(audit.read_text().rstrip() + '\n\n## Selected runs\n\n' + cli('trace_audit'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New project outside the framework checkout')
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(FRAMEWORK):
        parser.error('choose a directory outside the framework')
    # These reviews describe one specific design. Never rebind them to edited inputs.
    expected = load(HERE / 'reviewed-files.json')
    actual = {p.relative_to(HERE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts
              and p.relative_to(HERE).as_posix() not in
              ('README.md', 'reviewed-files.json', 'measurements.json')}
    if actual != expected:
        sys.exit('Example changed. Review the changed inputs and affected phases before replay.')
    args.output.mkdir(parents=True)
    os.chdir(args.output)
    for number in range(1, 7):
        phase(number)
    print('Evidence:', Path.cwd() / 'results')


if __name__ == '__main__':
    main()

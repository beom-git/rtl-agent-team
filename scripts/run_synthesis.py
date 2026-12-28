"""Run an approved synthesis command and bind its measured scope to P4."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import uuid

from document_paths import metadata
from verify_evidence import atomic_json, digest, source_paths


def inventory(root):
    details = {}
    files = source_paths(root, [], 'rtl/filelist_top.f', details)
    paths = set(files) | set(details['filelists']) | {metadata(root, 3, 'module-plan.json')}
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(paths)}


def scope(root):
    arch = json.loads(metadata(root, 2, 'functional-groups.json').read_text())
    plan = json.loads(metadata(root, 3, 'module-plan.json').read_text())
    return arch['ip'] + '_top_wrapper', {r['name'] for r in plan['modules']}


def synthesis_command(root, command, top):
    """Only the built-in Yosys flow may claim native synthesis evidence."""
    if not isinstance(command, list) or not command or not all(isinstance(arg, str) for arg in command):
        raise ValueError('invalid synthesis command')
    if Path(command[0]).name != 'yosys':
        return command
    details = {}
    source_paths(root, [], 'rtl/filelist_top.f', details)
    args = ['-I' + path.relative_to(root).as_posix() for path in details['includes']
            if path.is_relative_to(root)]
    args.extend('-D' + define for define in details['defines'])
    args.extend(path.relative_to(root).as_posix() for path in details['sources'])
    if (not details['sources'] or '-y' in details['filelist_args']
            or not all(re.fullmatch(r'[\w./=:+-]+', item) for item in args)
            or not re.fullmatch(r'\w+', top)):
        raise ValueError('use a site adapter for unsupported Yosys inputs')
    script = f"read_verilog -sv {' '.join(args)}; synth -top {top}; check -assert; stat"
    expected = [command[0], '-Q', '-p', script]
    if len(command) > 1 and command != expected:
        raise ValueError('use -- yosys to synthesize the active filelist and check the result')
    return expected


def reached(tool, top, body):
    if re.search(r'(?im)^\s*(?:ERROR:|FATAL:|RAT_SYNTH_FAIL\b|Verdict:\s*FAIL\b)', body):
        raise ValueError('failed synthesis log')
    if tool == 'yosys':
        # Use the final hierarchy, not the input filenames or intermediate statistics.
        before, marker, tail = body.rpartition('=== design hierarchy ===')
        stages = re.findall(r'(?m)^\d+\. Executing (SYNTH|CHECK) pass\b', before)
        if stages[-2:] != ['SYNTH', 'CHECK'] or not marker or 'End of script.' not in tail:
            raise ValueError('run Yosys stat after synthesis and retain the full log')
        names = re.findall(r'(?m)^[ \t]+\\?(\w+)[ \t]+[1-9]\d*[ \t]*$', tail.split('\n\n   Number of')[0])
        if not names or names[0] != top:
            raise ValueError('wrong synthesis top')
        return set(names[1:])
    # Site adapters emit these records from the final elaborated hierarchy.
    if re.findall(r'(?m)^RAT_SYNTH_STAGE (.+)$', body) != ['synthesis PASS', 'check PASS']:
        raise ValueError('expected successful synthesis and post-synthesis checks')
    if re.findall(r'(?m)^RAT_SYNTH_TOP (\w+)$', body) != [top]:
        raise ValueError('expected one measured synthesis top')
    return set(re.findall(r'(?m)^RAT_SYNTH_MODULE (\w+)$', body))


def validate(root, rows):
    top, modules = scope(root)
    if not modules or set(rows) != modules:
        raise ValueError('synthesis scope must match the P3 module set')
    current = inventory(root)
    receipts = {}
    for name, row in rows.items():
        run_id = row.get('run_id', '')
        if not re.fullmatch('[0-9a-f]{32}', run_id):
            raise ValueError('missing synthesis run ID')
        if run_id not in receipts:
            path = root / '.rat/state/synthesis' / (run_id + '.json')
            if path.resolve() != path:
                raise ValueError('unsafe synthesis record')
            run = json.loads(path.read_text())
            log = root / run['log']
            if (run['run_id'] != run_id or run['top'] != top or not run['command']
                    or run['tool'] != Path(run['command'][0]).name
                    or type(run['exit_code']) is not int or run['exit_code'] != 0
                    or run['verdict'] != 'PASS' or run['inputs'] != current
                    or Path(run['log']).is_absolute() or root not in log.parents
                    or log.resolve() != log or digest(log) != run['sha256']):
                raise ValueError('failed or stale synthesis run')
            if synthesis_command(root, run['command'], top) != run['command']:
                raise ValueError('incorrect synthesis invocation')
            measured = reached(run['tool'], top, log.read_text(errors='replace'))
            if sorted(measured) != run['modules']:
                raise ValueError('inconsistent synthesis hierarchy')
            receipts[run_id] = run
        run = receipts[run_id]
        if (name not in run['modules'] or row['method'] != run['tool']
                or any(row[k] != run[k] for k in ('verdict', 'log', 'sha256'))):
            raise ValueError('synthesis does not cover ' + name)


def execute(root, log_name, command):
    top, modules = scope(root)
    log = root / log_name
    if (not command or Path(log_name).is_absolute() or root not in log.parents
            or log.resolve() != log or not log_name.startswith(('results/', 'syn/'))):
        raise ValueError('use a new log under results/ or syn/ and provide the tool command')
    command = synthesis_command(root, command, top)
    run_id = uuid.uuid4().hex
    receipt = root / '.rat/state/synthesis' / (run_id + '.json')
    output = metadata(root, 4, 'synthesis.json')
    if receipt.resolve() != receipt or output.resolve() != output:
        raise ValueError('unsafe synthesis output')
    run = dict(run_id=run_id, inputs=inventory(root), command=command, top=top,
               log=log_name, tool=Path(command[0]).name, verdict='FAIL')
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('xb') as stream:
        run['exit_code'] = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT).returncode
    run['sha256'] = digest(log)
    try:
        if run['exit_code'] or run['inputs'] != inventory(root):
            raise ValueError('synthesis failed or inputs changed')
        found = reached(run['tool'], top, log.read_text(errors='replace'))
        run['modules'] = sorted(found)
        if not modules or modules - found:
            raise ValueError('unreached modules: ' + str(sorted(modules - found)))
        run['verdict'] = 'PASS'
    finally:
        atomic_json(receipt, run)
    row = dict(run_id=run_id, method=run['tool'], verdict='PASS', log=log_name, sha256=run['sha256'])
    atomic_json(output, {name: row for name in modules})
    return run_id


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--log', required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        command = args.command[1:] if args.command[:1] == ['--'] else args.command
        print(execute(args.root.resolve(), args.log, command))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))

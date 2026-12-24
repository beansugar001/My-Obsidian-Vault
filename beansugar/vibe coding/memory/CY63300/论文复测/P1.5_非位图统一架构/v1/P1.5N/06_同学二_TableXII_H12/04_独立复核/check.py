"""Usage: python check.py <H12 task directory>. Reads both ZIPs in place."""
from collections import Counter, deque
from pathlib import Path
from hashlib import sha256
import csv
import heapq
import io
import json
import re
import sys
import zipfile

if not __debug__:
    raise RuntimeError("Run without -O")
root = Path(sys.argv[1])
ret = root / "03_Gemini正式实验回传"
out = Path(__file__).resolve().parent
paper = {64: [3.8, 10, 10.8, 12.4, 15.6], 128: [4, 10.1, 11, 13, 17.8],
         256: [4.2, 10.3, 11.4, 14, 20.6], 512: [4.5, 10.7, 12.2, 15.8, 24.9]}
levels = [50, 75, 90, 99]


def digest(data):
    return sha256(data).hexdigest()


def manifest(data):
    pairs = [line.split("  ", 1) for line in data.decode("utf-8-sig").splitlines()]
    files = {path: value for value, path in pairs}
    assert len(files) == len(pairs)
    return files


def counters(text, name):
    lines = [s for s in text.splitlines() if s.startswith(name + ' ')]
    assert len(lines) == 1
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", lines[0])}


def replay(row, data, log):
    cap, live, n, kind = (row[key] for key in ('cap', 'live', 'n', 'kind'))
    stream = kind == 'stream'
    initial = live + 1 if stream else (64 if kind == 'query' else live)
    total = initial + (2 * (1000 + n) if stream else int(kind == 'first'))
    lines = data.splitlines()
    assert len(lines) == total + 1
    trace = sha256()
    spare = list(range(cap))
    quarantine = deque()
    blocks = deque(range(cap))
    active = {}
    generation = Counter()
    hist = [Counter(), Counter()]
    slot_hist = Counter()
    stall = [0, 0]
    previous = -1
    for num, line in enumerate(lines[1:], 1):
        fields = line.split(b',')
        j = num - initial - 1
        alloc = int(j < 0 or not stream or j % 2 == 1)
        region = int(j >= (2000 if stream else 0))
        idx = j // 2 % initial if stream and j >= 0 else num - 1
        assert int(fields[0]) == num and list(map(int, fields[2:6])) == [region, alloc, 0, 0]
        assert (int(fields[24]), int(fields[25]), int(fields[28])) == (len(active), len(quarantine), len(spare))
        assert len(active) + len(quarantine) + len(spare) == cap
        if alloc:
            assert idx not in active
            slot = heapq.heappop(spare)
            block = blocks.popleft()
            generation[block] += 1
            assert int(fields[26]) == generation[block]
            active[idx] = (block, slot)
            group = slot // 16
            expected = group if row['arch'] == 'ref' else (group + 1) // 2
        else:
            block, slot = active.pop(idx)
            if len(quarantine) == 8:
                old_block, old_slot = quarantine.popleft()
                blocks.appendleft(old_block)
                heapq.heappush(spare, old_slot)
            quarantine.append((block, slot))
            expected = slot // 32
        assert int(fields[27], 16) == 0x20000000 + block * 64
        assert int(fields[18]) == int(fields[19]) == slot
        assert int(fields[23]) == expected + 1
        start, accept, hit, commit, end = map(int, fields[6:11])
        assert previous < start <= accept <= hit <= commit <= end
        previous = end
        # Allocation checks group zero on acceptance, release starts a cycle later.
        assert hit - accept == expected + (1 - alloc)
        assert int(fields[11]) == end - start + 1
        trace.update(f"{region},{alloc},{idx},{block},{slot},{generation[block]}\n".encode())
        if region:
            hist[alloc][end - start + 1] += 1
            stall[alloc] += int(fields[21])
            if alloc:
                slot_hist[slot] += 1
                assert (int(fields[24]), int(fields[25])) == (live, 8 if stream else 0)
    assert trace.hexdigest() == row['trace_sha256']
    for i, label in enumerate(['free', 'alloc']):
        freq = hist[i]
        count = sum(freq.values())
        elapsed = sum(v * k for k, v in freq.items())
        assert (log['d_'+label], log['d_'+label+'_ex'], log['d_'+label+'_sec']) == (count, elapsed, stall[i])
        if count:
            assert count == n and elapsed / n == row[label+'_ex_mean']
            rank = (99 * count + 99) // 100
            for val in sorted(freq):
                rank -= freq[val]
                if rank <= 0:
                    assert val == row[label+'_ex_p99']
                    break
            if i:
                assert elapsed + n == row['raw_cycles']
    if stream:
        assert log['d_reuse_slot'] == log['d_reuse_blk'] == n
    return len(slot_hist), min(slot_hist.values(), default=0), max(slot_hist.values(), default=0)


def queries(data, row, log):
    count = row['n'] if row['kind'] == 'query' else 0
    records = data.splitlines()[1:]
    assert len(records) == count
    previous = -1
    for i, record in enumerate(records):
        idx, cycle, ptr, result = record.split(b',')
        assert int(idx) == i and int(cycle) > previous
        assert int(ptr, 16) == int(result, 16) == 0x20000000 + 64 * (i % 64)
        previous = int(cycle)
    if count:
        assert log['mbox1'] == row['paired_control']
        assert (log['mbox0'] - log['mbox1']) / count == row['paired_net']
        assert log['d_mc_hit'] == row['mc_hits'] == 0
        assert log['d_mc_miss'] == row['mc_misses'] == count
        assert log['d_mc_stall'] / count == row['mc_wait'] == 3


def run():
    src = next((root / "01_发给同学").glob('*H12_R1.zip'))
    assert digest(src.read_bytes()) == '789f346c1f519ed9c8808e4bd1d38fa0a9c858bd2aaa63eb0976544be96be020'
    original = zipfile.ZipFile(src)
    package = next(ret.glob('RETURN*.zip'))
    for file, value in manifest((ret / 'ARCHIVE_SHA256SUMS.txt').read_bytes()).items():
        assert digest((ret / file).read_bytes()) == value
    z = zipfile.ZipFile(package)
    hashes = manifest(z.read('SHA256SUMS.txt'))
    assert len(set(z.namelist())) == len(z.namelist()) == len(hashes) + 1
    for name, value in hashes.items():
        assert digest(z.read(name)) == value, name
    for file in ['summary.csv', 'summary.json', 'input_manifest.txt', 'SHA256SUMS.txt']:
        assert z.read(file) == (ret / file).read_bytes()
    inputs = z.read('input_manifest.txt')
    assert inputs == original.read('H12/SHA256SUMS.txt')
    for path, value in manifest(inputs).items():
        assert digest(original.read('H12/'+path)) == value
    print('CRC and SHA256 OK:', len(hashes), 'inputs:', len(manifest(inputs)))
    points = json.loads(original.read('H12/engine/points.json'))
    for t in points:
        pos = levels.index(t['occ']) + 1 if 'occ' in t else 0
        assert t['paper'] == paper[t['hat']][pos]
    report = json.loads(z.read('summary.json'))
    assert report['status'] == 'DONE' and report['counts'] == {'smoke': 7, 'full': 50}
    rows = report['rows']
    csv_rows = list(csv.DictReader(io.StringIO(z.read('summary.csv').decode('utf-8-sig'))))
    assert len(rows) == len(csv_rows) == 57
    assert len({(r['stage'], r['id']) for r in rows}) == 57
    results = {}
    environments = set()
    for r, c in zip(rows, csv_rows):
        assert all(c[key] == str(v) for key, v in r.items())
        name = r['id']
        prefix = f"evidence/{r['stage']}/{name}/{r['attempt']}/"
        def read(file):
            return z.read(prefix+file)
        result = json.loads(read('result.json'))
        assert result['status'] == r['status'] == 'PASS'
        assert result['identity']['manifest'] == digest(inputs)
        environments.add(result['identity']['env']['python'].split()[0])
        assert all(r[k] == v for k, v in result['stats'].items())
        assert all(r[k] == v for k, v in json.loads(read('task.json')).items())
        assert all(hashes[prefix+k] == v for k, v in result['hashes'].items())
        assert read('image.hex') == original.read('H12/engine/images/'+r['image']+'.hex')
        flags = read('x.f').decode()
        assert f"HAT_ENTRIES={r['cap']} " in flags
        assert ('candidate.v' in flags) == ('H12_PAIR=1' in flags) == (r['arch'] == 'pair')
        text = read('run.txt').decode()
        assert 'xsim v2022.2' in text and text.splitlines().count('N_DONE') == 1
        for f in ['xvlog.log','xelab.log','xsim.log','run.txt']:
            assert not re.search(rb'(?im)^\s*(FATAL:|ERROR:|SIM_FAIL|SIM_TIMEOUT)', read(f))
        stats, log = counters(text, 'SIM_PASS'), counters(text, 'REGION_END')
        assert all(stats[k] == 0 for k in ['faults','traps','alloc_err','free_err'])
        assert log['d_sec_stall'] == log['d_freeze'] == log['d_csr_7c3'] == r['csr_stalls']
        assert log['d_alloc_sec'] + log['d_free_sec'] + log['d_mc_stall'] == r['csr_stalls']
        assert stats['mbox0'] == log['mbox0'] == r['raw_cycles']
        assert r['raw_cycles'] / r['n'] == r['raw_per_op']
        slots = replay(r, read('ops.csv'), log)
        queries(read('queries.csv'), r, log)
        if r['stage'] == 'full':
            assert r['n'] == (1 if r['kind'] == 'first' else 100000)
            results[name] = dict(r, distinct_slots=slots[0], min_visits=slots[1], max_visits=slots[2])
        print(r['stage'], name, 'OK', slots)
    print('Python', environments)
    assert Counter(r['kind'] for r in results.values()) == {'stream':30,'query':4,'first':16}
    for r in results.values():
        cap, live = r['cap'], r['live']
        point = next((p for p in points if p['hat'] == cap and p.get('live',0) == live), None)
        if point:
            measured = r.get('paired_net', r['raw_per_op'])
            r['level'] = point.get('occ','lookup')
            r['reference'] = point['paper']
            r['diff_pct'] = 100 * (measured / point['paper'] - 1)
        if r['kind']=='stream' and r['arch']=='pair':
            ref = results[f'h{cap}_ref_live{live}']
            assert ref['trace_sha256'] == r['trace_sha256'] and ref['free_ex_mean'] == r['free_ex_mean']
            r['saving_pct'] = 100 * (1 - r['raw_cycles'] / ref['raw_cycles'])
    keys = list(dict.fromkeys(k for r in results.values() for k in r))
    with (out / 'review.csv').open('w', newline='', encoding='utf-8-sig') as fp:
        writer = csv.DictWriter(fp, fieldnames=keys)
        writer.writeheader()
        writer.writerows(results.values())
    print('OK: smoke 7, full 50, matched 15 pairs')


if __name__ == '__main__':
    run()

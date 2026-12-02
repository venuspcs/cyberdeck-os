"""Upgrade copy: 1.0.5 memory and jobs appear in the user data directory."""
import json, os, shutil, sys, tempfile

td = tempfile.mkdtemp()
home = os.path.join(td, 'home')
dest = os.path.join(td, 'data', 'aime')
os.makedirs(os.path.join(home, '.local', 'share', 'aime', 'jobs'), exist_ok=True)
legacy = os.path.join(home, '.local', 'share', 'aime')
open(os.path.join(legacy, 'memory.md'), 'w').write('remember the blue notebook\n')
json.dump({'turns': [{'role': 'user', 'text': 'where did I leave the notebook'}]}, open(os.path.join(legacy, 'gui-state.json'), 'w'))
json.dump({'id': 'job1', 'task': 'keep this job'}, open(os.path.join(legacy, 'jobs', 'job1.json'), 'w'))
os.environ['AIME_NO_MIGRATE'] = '0'
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from userdata import data_dir, jobs_dir, load_history, memory_file, migrate_legacy

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

ok(migrate_legacy(dest, home) is True, 'first launch copies the 1.0.5 folder')
ok(open(memory_file(dest)).read().startswith('remember the blue notebook'), 'memory.md is in the user data dir')
ok(json.load(open(os.path.join(dest, 'gui-state.json')))['turns'][0]['text'].startswith('where did I leave'), 'chat transcript is copied')
hist = load_history(dest)
ok(hist and 'notebook' in hist[0], 'recent questions are seeded from the old transcript')
ok(json.load(open(os.path.join(jobs_dir(dest), 'job1.json')))['task'] == 'keep this job', 'jobs are copied')
open(memory_file(dest), 'w').write('newer note\n')
ok(migrate_legacy(dest, home) is False, 'a later launch does not overwrite')
ok(open(memory_file(dest)).read() == 'newer note\n', 'the newer memory file stays')
same = os.path.join(td, 'same')
os.makedirs(same, exist_ok=True)
ok(migrate_legacy(same, home=same) is False, 'an empty home has nothing to copy')
# When dest and the 1.0.5 path are the same directory, nothing is duplicated onto itself.
legacy_as_dest = legacy
before = open(os.path.join(legacy, 'memory.md')).read()
migrate_legacy(legacy_as_dest, home)
ok(open(os.path.join(legacy, 'memory.md')).read() == before, 'migrating onto the 1.0.5 path leaves the file in place')
shutil.rmtree(td)
print('PASS userdata' if not fails else 'FAIL userdata')
sys.exit(1 if fails else 0)

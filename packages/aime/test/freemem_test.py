"""Per-app memory list: same user only, no shell, no SIGKILL."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import freemem

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

uid = 1000
sample = '\n'.join([
    '10 1000 2000000 firefox /usr/bin/firefox',
    '11 1000 500000 firefox /usr/bin/firefox',
    '12 1000 9000000 plasmashell /usr/bin/plasmashell',
    '13 1000 100000 konsole /usr/bin/konsole',
    '14 0 8000000 root-daemon /usr/sbin/something',
    '15 1001 4000000 other-user /usr/bin/chrome',
    '16 1000 300000 python3 python3 aime_gui.py',
    '17 1000 250000 node node server.mjs',
    '18 1000 700000 code /usr/bin/code',
])
apps = freemem.parse_ps(sample, uid)
names = [a['name'] for a in apps]
ok(names == ['firefox', 'code'], f'groups one user\'s apps and skips the shell, terminal, AIME, root, and other users ({names})')
firefox = apps[0]
ok(firefox['rss'] == 2500000 * 1024 and firefox['pids'] == [10, 11], 'rss is summed per app')
ok(not freemem.allow_argv(['kill', '-9', '10']), 'SIGKILL is not an allowed command')
ok(not freemem.allow_argv(['kill', '-KILL', '10']), 'kill -KILL is not allowed')
ok(not freemem.allow_argv(['sudo', 'kill', '10']), 'sudo is not allowed')
ok(not freemem.allow_argv(['sh', '-c', 'kill -TERM 10']), 'a shell is not allowed')
ok(freemem.allow_argv(freemem.PS_ARGV), 'ps is allowed')
ok(freemem.allow_argv(['kill', '-TERM', '10']), 'SIGTERM by pid is allowed')
seen = []
def run(argv):
    seen.append(list(argv))
    if argv[0] == 'ps':
        return 0, sample, ''
    return 0, '', ''
ticks = {'n': 0}
def clock():
    ticks['n'] += 1
    return ticks['n']
closed = freemem.close_apps(
    [{'name': 'firefox', 'rss': 100, 'pids': [10, 11], 'frees': 100}],
    run=run, wait=lambda _s: None, alive=lambda _pid: False, clock=clock,
)
ok(seen == [['kill', '-TERM', '10'], ['kill', '-TERM', '11']], f'only SIGTERM is sent ({seen})')
ok(closed[0]['stopped'] == 2, 'both processes are counted as stopped')
ok(all('-9' not in a and '-KILL' not in a and 'sudo' not in a for a in seen), 'the close path never escalates')
code_rss = int(2.5 * 1024 ** 3)
plan = freemem.plan(
    [{'name': 'code', 'rss': code_rss, 'pids': [1]}, {'name': 'firefox', 'rss': 2 * 1024 ** 3, 'pids': [2]}],
    need_bytes=4 * 1024 ** 3, have_bytes=3 * 1024 ** 3, headroom=2 * 1024 ** 3,
)
ok([a['name'] for a in plan['apps']] == ['code', 'firefox'], 'largest apps are closed until the gap is covered')
ok(plan['apps'][0]['frees'] == code_rss, 'each app reports how much it frees')
src = open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'freemem.py'), encoding='utf-8').read()
ok("'-KILL'" not in src and "'-9'" not in src and 'sudo' not in src, 'the module never force-kills or escalates')
print('PASS freemem' if not fails else 'FAIL freemem')
sys.exit(1 if fails else 0)

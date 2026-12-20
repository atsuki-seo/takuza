"""Probe: no statement runs while a resolution waits at an ask.

Intent: SPEC.md section 12.5 and SEMANTICS.md section 5.5: "Nothing runs
between the suspension and the answer". The model in tools/model has no
property for this, so the probe checks the text of SEMANTICS.md.

The probe reads four guards from the pseudo-code: the return of `run_exec`
after a statement that set `waiting`, the return of `advance` after `run_exec`,
the `open` flag of `apply` that skips `advance` for an answer of an `ask each`
that is not the last one, and the E0306 ban on asks in a trial (the one caller
of `run_exec` that does not test `waiting`). It then runs a small statement
machine that has only the guards it found, on the body

    ask each p in [0, 1]: ...     # two seats, no automatic answer
    set x = 1

with one queued trigger behind it, and reports whether `set x` or the trigger
ran before the last answer. Exit 1 when it did.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')
CHK = (ROOT / 'specs/komaji/CHECKER.md').read_text(encoding='utf-8')


def fn(name):
    return re.search(r'fn ' + name + r'\(.*?\n}\n', SEM, re.S).group(0)


guards = {
    'run_exec returns at an ask': bool(re.search(
        r'exec_stmt\(s, cx, stmt\)\?;[^\n]*\n\s*if s\.exec\.waiting\.is_some\(\) \{ return Ok\(\(\)\) \}', fn('run_exec'))),
    'advance returns at an ask': bool(re.search(
        r'run_exec\(s, cx\)\?;\s*if s\.exec\.waiting\.is_some\(\) \{ return Ok\(\(\)\) \}', fn('advance'))),
    'apply skips advance while an ask each is open': bool(re.search(
        r'if !open \{ advance\(&mut s, &mut cx\)', fn('apply'))) and bool(re.search(
        r'if w\.asks\.iter\(\)\.any\(\|q\| q\.answer\.is_none\(\)\) \{[^\n]*\n[^\n]*\n\s*open = true;', fn('apply'))),
    'a trial cannot ask (E0306, triggers included)': bool(re.search(
        r'\*\*`E0306`\.\*\* An `Ask` with or without `each`.*?and the triggers the body can start', CHK, re.S)),
}
for name, ok in guards.items():
    print(f'{"found  " if ok else "MISSING"} {name}')

state = {'x': 0, 'trigger_ran': False, 'waiting': None, 'next': 0}
body = ['ask_each', 'set_x']
queue = ['trigger']


def run_exec():
    while True:
        if state['next'] < len(body):
            stmt = body[state['next']]
            state['next'] += 1
            if stmt == 'ask_each':
                state['waiting'] = {0: None, 1: None}
                if guards['run_exec returns at an ask']:
                    return
            else:
                state['x'] = 1
        elif queue:
            queue.pop(0)
            state['trigger_ran'] = True
        else:
            return


def advance():
    run_exec()
    if state['waiting'] is not None and guards['advance returns at an ask']:
        return


def answer(seat):
    state['waiting'][seat] = 'pass'
    is_open = any(v is None for v in state['waiting'].values())
    if not is_open:
        state['waiting'] = None
    if not (is_open and guards['apply skips advance while an ask each is open']):
        advance()


advance()
early = []
if state['x'] or state['trigger_ran']:
    early.append('before the first answer')
answer(1)
if state['waiting'] is not None and (state['x'] or state['trigger_ran']):
    early.append('between the two answers')
answer(0)
done = state['x'] == 1 and state['trigger_ran'] and state['waiting'] is None
print(f'after the last answer: x = {state["x"]}, trigger ran: {state["trigger_ran"]}')
if early or not done or not all(guards.values()):
    print('DEFECT: a statement or a trigger ran while the ask waited: ' + (', '.join(early) or 'a guard is missing'))
    sys.exit(1)
print('ok: the statement after the ask and the queued trigger ran only after the last answer')

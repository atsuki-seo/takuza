"""Probe: does any statement run while an ask waits for an answer?

SPEC.md section 12.4 says that an answer to an `ask each` that other players
have not yet answered only stores the answer, and SEMANTICS.md section 5.5 that
nothing runs between the suspension and the answer. The TLA+ model has no
property for this. This probe reads the guards of SEMANTICS.md sections 5.2,
7.2, 8.1, and 9.2, runs a small statement machine with them on an action body
`let c = ask each p in players: ...` then `set x = 1`, sends every kind of move
while the ask waits, and reports whether `set x = 1` ran before the last answer.
Exit 1 when it ran, 0 when it did not, 2 when the text cannot be read.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')


def section(text, heading):
    m = re.search(r'^(#+) ' + re.escape(heading) + r'\s*$', text, re.M)
    if not m:
        sys.exit(f'cannot find heading {heading!r}')
    level = len(m.group(1))
    rest = text[m.end():]
    end = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:end.start()] if end else rest


def rust(heading):
    sec = section(SEM, heading)
    if '```rust' not in sec:
        print(f'no pseudo-code in {heading}. Update the probe.')
        sys.exit(2)
    return sec.split('```rust', 1)[1].split('```', 1)[0]


loop = rust('5.2 The statement loop')
adv = rust('7.2 Advance')
dec = rust('8.1 The current decision')
app = rust('9.2 The procedure')

guards = {
    'run_exec returns after a statement that set waiting':
        bool(re.search(r'exec_stmt\(s, cx, stmt\)\?;.*?\n\s*if s\.exec\.waiting\.is_some\(\) \{ return Ok\(\(\)\) \}', loop)),
    'run_exec checks waiting before it starts a statement':
        bool(re.search(r'loop \{\s*\n\s*if s\.exec\.waiting\.is_some\(\)', loop)),
    'advance returns while an ask waits':
        bool(re.search(r'run_exec\(s, cx\)\?;\s*\n\s*if s\.exec\.waiting\.is_some\(\) \{ return Ok\(\(\)\) \}', adv)),
    'decision is the ask while one waits':
        bool(re.search(r'if let Some\(w\) = &s\.exec\.waiting \{ return Ask', dec)),
    'an answer that leaves seats open sets open':
        bool(re.search(r'if w\.asks\.iter\(\)\.any\(\|q\| q\.answer\.is_none\(\)\) \{.*?open = true;', app, re.S)),
    'apply skips advance while open':
        bool(re.search(r'if !open \{ advance\(', app)),
}
for name, ok in guards.items():
    print(f'  {name}: {ok}')


class Machine:
    """One body: statement 0 is the ask each of seats 0 and 1, statement 1 is `set x = 1`."""

    def __init__(self):
        self.next = 0
        self.x = 0
        self.waiting = None
        self.frames = True

    def run_exec(self):
        while self.frames:
            if guards['run_exec checks waiting before it starts a statement'] and self.waiting:
                return
            if self.next == 0:
                self.next = 1
                self.waiting = {0: None, 1: None}
                if guards['run_exec returns after a statement that set waiting']:
                    return
            elif self.next == 1:
                self.next = 2
                self.x = 1
            else:
                self.frames = False

    def advance(self):
        self.run_exec()
        if guards['advance returns while an ask waits'] and self.waiting:
            return

    def decision(self):
        if self.waiting and guards['decision is the ask while one waits']:
            return 'ask'
        return 'turn'

    def apply(self, kind, seat=None):
        d = self.decision()
        if kind == 'answer' and d == 'ask':
            if self.waiting[seat] is not None:
                return 'stale'
            self.waiting[seat] = 'answer'
            opened = any(v is None for v in self.waiting.values())
            if not opened:
                self.waiting = None
            if not (opened and guards['an answer that leaves seats open sets open']
                    and guards['apply skips advance while open']):
                self.advance()
            return 'accepted'
        if kind in ('act', 'submit') and d != ('turn' if kind == 'act' else 'simultaneous'):
            return 'wrong move'
        self.advance()
        return 'accepted'


defect = False
for moves in ([('act', None)], [('submit', None)], [('answer', 0)], [('answer', 0), ('answer', 0)],
              [('answer', 1), ('act', None)]):
    m = Machine()
    m.advance()
    log = []
    for kind, seat in moves:
        log.append(f'{kind}{"" if seat is None else f"({seat})"} -> {m.apply(kind, seat)}')
    ran = m.x == 1
    print(f'while the ask waits: {"; ".join(log)}; set x = 1 ran: {ran}')
    defect |= ran

m = Machine()
m.advance()
m.apply('answer', 0)
m.apply('answer', 1)
print(f'after both answers: set x = 1 ran: {m.x == 1}')
if m.x != 1:
    print('the body never resumes. Update the probe.')
    sys.exit(2)
print('intent: `set x = 1` runs only after the last answer.')
sys.exit(1 if defect else 0)

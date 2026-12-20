import fnmatch
import importlib.util
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('doc_check', os.path.join(HERE, 'doc_check.py'))
doc_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doc_check)

GAP = ['Id', 'Mechanic', 'Class', 'Criterion', 'Workaround in the example', 'Proposal',
       'New construct', 'Decision']
COLUMNS = {
    'gap': GAP,
    'summary': GAP + ['Sources', 'Fork'],
    'arena': ['Fork', 'Rubric', 'Candidates', 'Judge family', 'Base', 'Grafts', 'Decision'],
    'interrogate': ['Id', 'Finding', 'Proof', 'Resolution', 'Regression'],
    'prior-art': ['Concept', 'Ludii', 'GDL and GDL-II', 'Regular Boardgames', 'boardgame.io', 'Sources'],
}
CLASSES = {'spec-change', 'built-in', 'out-of-scope', 'covered'}
CRITERIA = {
    'spec-change': {'common-and-finite'},
    'built-in': {'common-and-finite'},
    'out-of-scope': {'free-text', 'real-time', 'unbounded-choice'},
    'covered': {'-'},
}
EXEMPT_WHEN_COVERED = {'Workaround in the example', 'Proposal', 'New construct'}
STATUS_FOR_CLASS = {
    'spec-change': 'Changed in 0.3',
    'built-in': 'Changed in 0.3',
    'out-of-scope': 'Decided in 0.3',
}
PRIOR_ART_CONCEPTS = ['ask', 'simultaneous', 'visibility', 'move tree', 'handle', 'trigger', 'flow']
GAPS_DIR = 'docs/research/gaps'
OPEN_QUESTIONS = 'docs/decisions/open-questions.md'

ERRORS = {
    'R001': 'no table found',
    'R002': 'columns are missing or out of order',
    'R003': 'empty cell',
    'R004': 'unknown class',
    'R005': 'criterion does not fit the class',
    'R006': 'decision is neither pending nor a link of the right kind',
    'R007': 'pending is accepted only with --allow-pending',
    'R008': 'source is listed more than once',
    'R009': 'gap row is missing from every Sources cell',
    'R010': 'source names no gap row',
    'R011': 'linked entry has the wrong status for the class',
    'R012': 'linked entry lacks a Status, Choice, or Alternatives line',
    'R013': 'link target does not exist',
    'R014': 'fork is neither yes nor no',
    'R015': 'fork row links to an entry without an arena report',
    'R016': 'rubric does not name D3',
    'R017': 'judge family is also a candidate family',
    'R018': 'proof does not link to a script in tools/probes/',
    'R019': 'regression names no artifact that a check runs',
    'R020': 'required concept has no row',
    'R021': 'sources cell has no http link',
    'R022': 'new construct is missing from its game',
    'R023': 'skill file has no front matter',
    'R024': 'skill front matter lacks name or description',
    'R025': 'skill name differs from its folder',
    'R026': 'row has the wrong number of cells',
    'R027': 'hand trace section has no link to SPEC.md, CHECKER.md, or SEMANTICS.md',
    'R028': 'new construct is neither a pattern in backticks nor rule-only',
    'R029': 'base is not the label of a candidate',
}

MISSING = None
LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)\)')
TICKS = re.compile(r'`([^`]+)`')


class Report:
    def __init__(self):
        self.errors = []

    def add(self, code, where, detail=''):
        assert code in ERRORS, code
        self.errors.append((code, where, detail))


def split_row(line):
    body = line.strip()
    if body.startswith('|'):
        body = body[1:]
    if body.endswith('|'):
        body = body[:-1]
    cells, cur, tick = [], '', False
    for ch in body:
        if ch == '`':
            tick = not tick
        if ch == '|' and not tick:
            cells.append(cur.strip())
            cur = ''
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def first_table(text):
    lines = text.splitlines()
    in_code = False
    for i, line in enumerate(lines):
        if line.startswith('```'):
            in_code = not in_code
        if in_code or not line.lstrip().startswith('|'):
            continue
        if i + 1 < len(lines) and re.match(r'^\s*\|[\s:|-]+\|\s*$', lines[i + 1]):
            header = split_row(line)
            rows = []
            for j in range(i + 2, len(lines)):
                if not lines[j].lstrip().startswith('|'):
                    break
                rows.append((j + 1, split_row(lines[j])))
            return header, rows
    return None, []


def links(cell):
    return LINK.findall(cell)


def resolve(base_file, target):
    file_part, _, frag = target.partition('#')
    dest = os.path.abspath(os.path.join(os.path.dirname(base_file), file_part)) if file_part else os.path.abspath(base_file)
    return dest, frag


def anchors(path):
    return doc_check.headings(path)


def entry_lines(path, frag):
    if not os.path.exists(path) or frag not in anchors(path):
        return None
    out, on, in_code, seen = [], False, False, {}
    for line in open(path, encoding='utf-8'):
        if line.startswith('```'):
            in_code = not in_code
        if not in_code and line.startswith('#'):
            a = doc_check.anchor(line.lstrip('#'))
            n = seen.get(a, 0)
            seen[a] = n + 1
            a = a if n == 0 else f'{a}-{n}'
            if on:
                break
            on = a == frag
            continue
        if on:
            out.append(line.rstrip('\n'))
    return out


def entry_status(lines):
    for line in lines:
        m = re.match(r'^- \*\*Status\.\*\* (.*)$', line)
        if m:
            return m.group(1).strip()
    return None


def has_three_lines(lines):
    return all(any(line.startswith(f'- **{k}.**') for line in lines)
               for k in ('Status', 'Choice', 'Alternatives'))


def link_to(path, cell, suffix, rep, where):
    for target in links(cell):
        dest, frag = resolve(path, target)
        if dest.replace(os.sep, '/').endswith(suffix):
            if not os.path.exists(dest) or (frag and frag not in anchors(dest)):
                rep.add('R013', where, target)
                return MISSING
            return dest, frag
    rep.add('R006', where, cell)
    return MISSING


def table_rows(path, kind, rep):
    text = open(path, encoding='utf-8').read()
    header, rows = first_table(text)
    if header is None:
        rep.add('R001', path)
        return []
    if header != COLUMNS[kind]:
        rep.add('R002', path, f'got {header}')
        return []
    out = []
    for lineno, cells in rows:
        where = f'{path}:{lineno}'
        if len(cells) != len(header):
            rep.add('R026', where, f'{len(cells)} cells')
            continue
        row = dict(zip(header, cells))
        covered = row.get('Class') == 'covered'
        for col, val in row.items():
            if not val and not (covered and col in EXEMPT_WHEN_COVERED):
                rep.add('R003', where, col)
        out.append((where, row))
    return out


def check_class(where, row, rep):
    cls = row['Class']
    if cls not in CLASSES:
        rep.add('R004', where, cls)
        return
    if row['Criterion'] not in CRITERIA[cls]:
        rep.add('R005', where, f'{cls} with {row["Criterion"]}')


def pending_ok(where, rep, allow_pending):
    if not allow_pending:
        rep.add('R007', where)


def section(path, title):
    out, on, in_code = [], False, False
    for line in open(path, encoding='utf-8').read().splitlines():
        if line.startswith('```'):
            in_code = not in_code
        if not in_code and re.match(r'^#{1,2} ', line):
            if on:
                break
            on = line == f'## {title}'
            continue
        if on:
            out.append(line)
    return '\n'.join(out)


def check_hand_trace(path, root, rep):
    specs = {os.path.join(root, 'specs', 'komaji', f) for f in ('SPEC.md', 'CHECKER.md', 'SEMANTICS.md')}
    for t in links(section(path, 'Hand trace')):
        dest, frag = resolve(path, t)
        if not t.startswith('/') and dest in specs and frag and os.path.exists(dest) and frag in anchors(dest):
            return
    rep.add('R027', path)


def check_gap(path, root, rep, allow_pending):
    check_hand_trace(path, root, rep)
    slug = os.path.splitext(os.path.basename(path))[0]
    game = os.path.join(root, 'examples', f'{slug}.kmj')
    summary = os.path.join(root, GAPS_DIR, 'summary.md')
    for where, row in table_rows(path, 'gap', rep):
        check_class(where, row, rep)
        decision = row['Decision']
        if decision == 'pending':
            pending_ok(where, rep, allow_pending)
            continue
        target = link_to(path, decision, 'summary.md', rep, where)
        if target is MISSING:
            continue
        if summary_row_changed(summary, target[1], root):
            text = open(game, encoding='utf-8').read() if os.path.exists(game) else ''
            patterns = TICKS.findall(row['New construct'])
            if row['Class'] in ('spec-change', 'built-in') and not patterns and row['New construct'] != 'rule-only':
                rep.add('R028', where, row['New construct'])
            for pattern in patterns:
                if pattern not in text:
                    rep.add('R022', where, f'{pattern} in {game}')


def summary_row_changed(summary, frag, root):
    header, rows = first_table(open(summary, encoding='utf-8').read())
    if header != COLUMNS['summary']:
        return False
    for _, cells in rows:
        row = dict(zip(header, cells))
        if row_anchor(row['Id']) == frag:
            target = None
            for t in links(row['Decision']):
                dest, f = resolve(summary, t)
                if dest.replace(os.sep, '/').endswith(OPEN_QUESTIONS):
                    target = (dest, f)
            if target is None:
                return False
            lines = entry_lines(*target)
            return lines is not None and (entry_status(lines) or '').startswith('Changed in 0.3')
    return False


def row_anchor(id_cell):
    m = re.search(r'<a id="([^"]+)"></a>', id_cell)
    return m.group(1) if m else None


def gap_sources(root):
    out = set()
    d = os.path.join(root, GAPS_DIR)
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if f.endswith('.md') and f != 'summary.md':
            header, rows = first_table(open(os.path.join(d, f), encoding='utf-8').read())
            if header == COLUMNS['gap']:
                for _, cells in rows:
                    if cells:
                        out.add(f'{f[:-3]}#{cells[0]}')
    return out


def check_summary(path, root, rep, allow_pending):
    seen = {}
    for where, row in table_rows(path, 'summary', rep):
        check_class(where, row, rep)
        for src in re.findall(r'[a-z0-9_]+#[A-Za-z0-9-]+', row['Sources']):
            seen.setdefault(src, []).append(where)
        if row['Fork'] not in ('yes', 'no'):
            rep.add('R014', where, row['Fork'])
        decision = row['Decision']
        if decision == 'pending':
            pending_ok(where, rep, allow_pending)
            continue
        target = link_to(path, decision, OPEN_QUESTIONS, rep, where)
        if target is MISSING:
            continue
        lines = entry_lines(*target) or []
        if not has_three_lines(lines):
            rep.add('R012', where, target[1])
        status = entry_status(lines) or ''
        want = STATUS_FOR_CLASS.get(row['Class'])
        if want and not status.startswith(want):
            rep.add('R011', where, f'{target[1]}: {status}')
        if row['Class'] == 'covered' and status.startswith(('Open', 'Deferred')):
            rep.add('R011', where, f'{target[1]}: {status}')
        if row['Fork'] == 'yes':
            arena = [t for t in links('\n'.join(lines)) if '/research/arena/' in resolve(target[0], t)[0].replace(os.sep, '/')]
            if not arena:
                rep.add('R015', where, target[1])
            for t in arena:
                dest, _ = resolve(target[0], t)
                if os.path.exists(dest):
                    check_arena(dest, root, rep, allow_pending)
                else:
                    rep.add('R013', where, t)
    known = gap_sources(root)
    for src, wheres in sorted(seen.items()):
        if len(wheres) > 1:
            rep.add('R008', wheres[1], src)
        if src not in known:
            rep.add('R010', wheres[0], src)
    for src in sorted(known - set(seen)):
        rep.add('R009', path, src)


def families(cell):
    return {f.strip().lower() for f in re.findall(r'\(([^)]+)\)', cell)}


def candidate_labels(cell):
    return {piece.split()[0] for piece in re.split(r'\([^)]+\)\s*,?', cell) if piece.strip()}


def check_arena(path, root, rep, allow_pending):
    for where, row in table_rows(path, 'arena', rep):
        if row['Base'] not in candidate_labels(row['Candidates']):
            rep.add('R029', where, row['Base'])
        if not re.search(r'\bD3\b', row['Rubric']):
            rep.add('R016', where)
        judge = row['Judge family'].strip().lower()
        if judge in families(row['Candidates']):
            rep.add('R017', where, judge)


CFG_KEYWORDS = {'CONSTANT', 'CONSTANTS', 'INIT', 'NEXT', 'SPECIFICATION', 'PROPERTY', 'PROPERTIES',
                'INVARIANT', 'INVARIANTS', 'SYMMETRY', 'VIEW', 'CONSTRAINT', 'CONSTRAINTS',
                'ACTION_CONSTRAINT', 'ACTION_CONSTRAINTS', 'CHECK_DEADLOCK', 'POSTCONDITION', 'ALIAS'}
RUNNERS = ('tools/check.sh', 'tools/model/check.sh')
EVIDENCE_DIRS = ('tools/probes/', 'tools/grammar_cases/')


def read(path):
    return open(path, encoding='utf-8').read() if os.path.isfile(path) else ''


def runner_globs(root):
    out = set()
    for f in RUNNERS:
        out.update(re.findall(r'tools/(?:probes|grammar_cases)/[\w./*?-]+', read(os.path.join(root, f))))
    return out


def model_properties(root):
    names = set()
    model = os.path.join(root, 'tools/model')
    for d, _, fs in os.walk(model):
        for f in fs:
            if not f.endswith('.cfg'):
                continue
            on = False
            for tok in re.sub(r'\\\*.*', '', read(os.path.join(d, f))).split():
                if tok in CFG_KEYWORDS:
                    on = tok in ('INVARIANT', 'INVARIANTS')
                elif on:
                    names.add(tok)
    m = re.search(r'(?m)^WITNESSES="([^"]*)"', read(os.path.join(model, 'check.sh')))
    if m:
        names.update(m.group(1).split())
    return names


def glob_runs(glob, rel):
    a, b = glob.split('/'), rel.split('/')
    return len(a) == len(b) and all(fnmatch.fnmatchcase(y, x) for x, y in zip(a, b))


def check_interrogate(path, root, rep, allow_pending):
    globs = runner_globs(root)
    properties = model_properties(root)
    for where, row in table_rows(path, 'interrogate', rep):
        proofs = [resolve(path, t)[0] for t in links(row['Proof'])]
        probes = os.path.join(root, 'tools', 'probes') + os.sep
        if not any(p.startswith(probes) and os.path.isfile(p) for p in proofs):
            rep.add('R018', where, row['Proof'])
        resolution, regression = row['Resolution'], row['Regression']
        if resolution == 'pending':
            pending_ok(where, rep, allow_pending)
            if regression != 'pending':
                check_regression(where, regression, root, globs, properties, rep)
            continue
        targets = links(resolution)
        if not targets:
            rep.add('R006', where, resolution)
        fixed = False
        for t in targets:
            dest, frag = resolve(path, t)
            if not os.path.exists(dest) or (frag and dest.endswith('.md') and frag not in anchors(dest)):
                rep.add('R013', where, t)
                continue
            rel = os.path.relpath(dest, root).replace(os.sep, '/')
            if rel.startswith('specs/'):
                fixed = True
            elif rel == OPEN_QUESTIONS:
                if not has_three_lines(entry_lines(dest, frag) or []):
                    rep.add('R012', where, frag)
            else:
                rep.add('R006', where, t)
        if fixed or regression != '-':
            check_regression(where, regression, root, globs, properties, rep)


def check_regression(where, cell, root, globs, properties, rep):
    ok = False
    for n in TICKS.findall(cell):
        if os.path.isfile(os.path.join(root, n)):
            rel = os.path.relpath(os.path.join(root, n), root).replace(os.sep, '/')
            if rel.startswith(EVIDENCE_DIRS) and any(glob_runs(g, rel) for g in globs):
                ok = True
        elif n in properties:
            ok = True
    if not ok:
        rep.add('R019', where, cell)


def check_prior_art(path, root, rep, allow_pending):
    rows = table_rows(path, 'prior-art', rep)
    for where, row in rows:
        if not re.search(r'\]\(https?://', row['Sources']):
            rep.add('R021', where)
    if rows:
        concepts = ' | '.join(row['Concept'].lower() for _, row in rows)
        for c in PRIOR_ART_CONCEPTS:
            if not re.search(rf'\b{re.escape(c)}', concepts):
                rep.add('R020', path, c)


def check_skill(path, root, rep, allow_pending):
    text = open(path, encoding='utf-8').read()
    m = re.match(r'^---\n(.*?)\n---\n', text, flags=re.S)
    if not m:
        rep.add('R023', path)
        return
    fields = dict(re.findall(r'(?m)^([a-z_-]+):\s*(.*)$', m.group(1)))
    if not fields.get('name', '').strip() or not fields.get('description', '').strip():
        rep.add('R024', path)
        return
    folder = os.path.basename(os.path.dirname(os.path.abspath(path)))
    if fields['name'].strip() != folder:
        rep.add('R025', path, f'{fields["name"]} in {folder}')


CHECKS = {
    'gap': check_gap,
    'summary': check_summary,
    'arena': check_arena,
    'interrogate': check_interrogate,
    'prior-art': check_prior_art,
    '--skill': check_skill,
}


def run(kind, files, root, allow_pending):
    root = os.path.abspath(root)
    rep = Report()
    for f in files:
        if not os.path.isfile(f):
            rep.add('R013', f)
            continue
        CHECKS[kind](f, root, rep, allow_pending)
    return rep.errors


def parse_case(path):
    lines = open(path, encoding='utf-8').read().splitlines()
    m = re.match(r'^(\S+)((?: --allow-pending)?) (\S+(?: \S+)*) => (ok|R\d{3})$', lines[0])
    if not m:
        raise SystemExit(f'{path}: bad first line {lines[0]!r}')
    kind, flag, files, expect = m.groups()
    parts, cur = {}, None
    for line in lines[1:]:
        h = re.match(r'^=== (\S+)$', line)
        if h:
            cur = h.group(1)
            parts[cur] = []
        elif cur is not None:
            parts[cur].append(line)
    return kind, bool(flag), files.split(), expect, {k: '\n'.join(v) + '\n' for k, v in parts.items()}


def selftest(folder):
    failed, used = 0, set()
    for sub, want_ok in (('good', True), ('bad', False)):
        d = os.path.join(folder, sub)
        for name in sorted(os.listdir(d)):
            if not name.endswith('.case'):
                continue
            path = os.path.join(d, name)
            kind, allow, files, expect, parts = parse_case(path)
            with tempfile.TemporaryDirectory() as tmp:
                for rel, body in parts.items():
                    p = os.path.join(tmp, rel)
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    open(p, 'w', encoding='utf-8').write(body)
                here = os.getcwd()
                os.chdir(tmp)
                try:
                    errors = run(kind, files, '.', allow)
                finally:
                    os.chdir(here)
            codes = sorted({e[0] for e in errors})
            if want_ok:
                good = expect == 'ok' and not codes
            else:
                good = expect != 'ok' and codes == [expect]
                used.add(expect)
            failed += not good
            print(f"{'OK  ' if good else 'BAD '} {sub}/{name} expects {expect}, got {codes or 'ok'}")
    for code in sorted(set(ERRORS) - used):
        failed += 1
        print(f'BAD  error id {code} has no bad case')
    print(f'selftest: {failed} failures')
    return 1 if failed else 0


def main(argv):
    if len(argv) >= 2 and argv[1] == '--selftest':
        return selftest(argv[2] if len(argv) > 2 else os.path.join(HERE, 'research_cases'))
    allow = '--allow-pending' in argv
    args = [a for a in argv[1:] if a != '--allow-pending']
    if not args or args[0] not in CHECKS:
        print('usage: research_check.py (gap|summary|arena|interrogate|prior-art|--skill) [--allow-pending] FILE...')
        print('       research_check.py --selftest [CASES]')
        return 2
    kind, files = args[0], args[1:]
    root = os.path.dirname(HERE)
    errors = run(kind, files, root, allow)
    for code, where, detail in errors:
        print(f'{code} {where}: {ERRORS[code]}{": " + detail if detail else ""}')
    print(f'{kind}: {len(files)} file(s), {len(errors)} problem(s)')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

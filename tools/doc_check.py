import json
import os
import re
import sys


def anchor(title):
    t = title.strip().lower()
    t = re.sub(r'[^\w\- ]', '', t)
    return t.replace(' ', '-')


def headings(path):
    out = set()
    seen = {}
    in_code = False
    for line in open(path, encoding='utf-8'):
        if line.startswith('```'):
            in_code = not in_code
        if not in_code and line.startswith('#'):
            a = anchor(line.lstrip('#'))
            n = seen.get(a, 0)
            seen[a] = n + 1
            out.add(a if n == 0 else f'{a}-{n}')
        if not in_code:
            out.update(re.findall(r'<a id="([^"]+)"></a>', line))
    return out


def check_links(root):
    problems = []
    md = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs
          if f.endswith('.md') and '.venv' not in d and '.git' not in d]
    for path in md:
        text = open(path, encoding='utf-8').read()
        for m in re.finditer(r'\]\(([^)\s]+)\)', text):
            target = m.group(1)
            if target.startswith(('http://', 'https://', 'mailto:')):
                continue
            file_part, _, frag = target.partition('#')
            dest = os.path.normpath(os.path.join(os.path.dirname(path), file_part)) if file_part else path
            if not os.path.exists(dest):
                problems.append(f'{path}: missing file {target}')
                continue
            if frag and dest.endswith('.md') and frag not in headings(dest):
                problems.append(f'{path}: missing anchor {target}')
    return problems


def check_keywords(root):
    spec = open(os.path.join(root, 'specs/komaji/SPEC.md'), encoding='utf-8').read()
    sec = spec.split('### 3.5 Keywords')[1].split('\n### ')[0]
    blocks = re.findall(r'```\n(.*?)```', sec, flags=re.S)
    spec_hard, spec_soft = set(blocks[0].split()), set(blocks[1].split())
    g = open(os.path.join(root, 'specs/komaji/grammar.ebnf'), encoding='utf-8').read()
    g = re.sub(r'/\*.*?\*/', '', g, flags=re.S)

    def rule(name):
        m = re.search(rf'(?m)^{name}\s*::=(.*?)(?=^\S)', g + '\nend', flags=re.S)
        return set(re.findall(r'"([a-z_]+)"', m.group(1)))

    hard, soft = rule('hard_kw'), rule('gesture_kw') | rule('other_soft_kw')
    used = set(re.findall(r'"([a-z_]+)"', g))
    problems = []
    for label, a, b in [('SPEC reserved vs grammar hard_kw', spec_hard, hard),
                        ('SPEC contextual vs grammar soft_kw', spec_soft, soft)]:
        if a != b:
            problems.append(f'{label}: only SPEC {sorted(a - b)}, only grammar {sorted(b - a)}')
    if hard & soft:
        problems.append(f'in both hard_kw and soft_kw: {sorted(hard & soft)}')
    loose = used - hard - soft
    if loose:
        problems.append(f'quoted in grammar but in neither list: {sorted(loose)}')
    return problems


def code_rows(path, columns):
    rows = {}
    for line in open(path, encoding='utf-8'):
        m = re.match(r'^\| `([EW]\d{4})` \|(.*)$', line)
        if m:
            cells = [c.strip() for c in m.group(2).split('|')]
            rows[m.group(1)] = cells[columns]
    return rows


def check_error_tables(root):
    spec = code_rows(os.path.join(root, 'specs/komaji/SPEC.md'), 0)
    checker = code_rows(os.path.join(root, 'specs/komaji/CHECKER.md'), 1)
    problems = []
    for code in sorted(set(spec) | set(checker)):
        if code not in checker:
            problems.append(f'error code {code} is in SPEC.md section 17 but not in CHECKER.md section 12')
        elif code not in spec:
            problems.append(f'error code {code} is in CHECKER.md section 12 but not in SPEC.md section 17')
        elif spec[code] != checker[code]:
            problems.append(f'error code {code} has different wording in SPEC.md and CHECKER.md')
    return problems


def walk(node, ids, problems, where):
    if isinstance(node, dict):
        if 'kind' in node and 'id' in node:
            if node['id'] in ids:
                problems.append(f'{where}: duplicate id {node["id"]}')
            ids.add(node['id'])
        for v in node.values():
            walk(v, ids, problems, where)
    elif isinstance(node, list):
        for v in node:
            walk(v, ids, problems, where)


def check_ir_json(root):
    text = open(os.path.join(root, 'specs/komaji/ir-schema.md'), encoding='utf-8').read()
    problems = []
    blocks = re.findall(r'```json\n(.*?)```', text, flags=re.S)
    for i, b in enumerate(blocks, 1):
        try:
            data = json.loads(b)
        except json.JSONDecodeError as e:
            problems.append(f'ir-schema json block {i}: {e}')
            continue
        walk(data, set(), problems, f'ir-schema json block {i}')
    return problems, len(blocks)


def check_examples_table(root):
    spec = open(os.path.join(root, 'specs/komaji/SPEC.md'), encoding='utf-8').read()
    sec = spec.split('\n## 19. Reference examples')[1].split('\n## ')[0]
    listed = set(re.findall(r'^\| \[[^\]]+\]\(\.\./\.\./examples/([^)]+\.kmj)\)', sec, flags=re.M))
    files = {f for f in os.listdir(os.path.join(root, 'examples')) if f.endswith('.kmj')}
    return [f'examples/{f} has no row in SPEC.md section 19' for f in sorted(files - listed)] + \
           [f'SPEC.md section 19 lists {f}, which is not in examples/' for f in sorted(listed - files)]


def check_open_questions(root):
    path = 'docs/decisions/open-questions.md'
    text = open(os.path.join(root, path), encoding='utf-8').read()
    problems = []
    for entry in re.split(r'(?m)^### ', text)[1:]:
        status = re.search(r'(?m)^- \*\*Status\.\*\* (.*)$', entry)
        if not status or '0.3' not in status.group(1):
            continue
        for key in ('Choice', 'Alternatives'):
            if not re.search(rf'(?m)^- \*\*{key}\.\*\* ', entry):
                problems.append(f'{path}: entry "{entry.splitlines()[0]}" has a 0.3 Status but no {key} line')
    return problems


LABEL = re.compile(r'^ +label en: ".*", ja: "')


def check_example_style(root):
    """The style rules of .claude/skills/komaji-port-game/SKILL.md, section 2."""
    problems = []
    for name in sorted(f for f in os.listdir(os.path.join(root, 'examples')) if f.endswith('.kmj')):
        path = f'examples/{name}'
        lines = open(os.path.join(root, path), encoding='utf-8').read().splitlines()
        code = [re.sub(r'"(\\.|[^"\\\n])*"', '""', line) for line in lines]
        for i, line in enumerate(code):
            indent = len(line) - len(line.lstrip(' '))
            if '#' in line:
                problems.append(f'{path}:{i + 1}: comment')
            if line.strip() and (indent % 2 or line[indent] == '\t'):
                problems.append(f'{path}:{i + 1}: indentation is not a multiple of two spaces')
        game = next((i for i, line in enumerate(code) if line.startswith('game ')), None)
        header = []
        if game is not None:
            for line in lines[game + 1:]:
                if line.strip() and not line.startswith(' '):
                    break
                header.append(line)
        if not any(LABEL.match(line) for line in header):
            problems.append(f'{path}: the game header has no label line with en and ja')
        for i, line in enumerate(code):
            if not re.match(r'^ *(simultaneous )?action \w', line):
                continue
            end, depth = i, 0
            while True:
                depth += code[end].count('(') - code[end].count(')')
                if depth == 0 and code[end].rstrip().endswith(':') or end + 1 == len(code):
                    break
                end += 1
            if end + 1 == len(lines) or not LABEL.match(lines[end + 1]):
                problems.append(f'{path}:{i + 1}: the action has no label line with en and ja after its header')
        if not any(re.match(r'^view\b', line) for line in code):
            problems.append(f'{path}: no view section')
    return problems


def main(root):
    problems = check_links(root) + check_keywords(root) + check_error_tables(root) + check_examples_table(root) + \
        check_open_questions(root) + check_example_style(root)
    ir_problems, n = check_ir_json(root)
    problems += ir_problems
    for p in problems:
        print(p)
    print(f'{len(problems)} problems, {n} IR json blocks checked')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))

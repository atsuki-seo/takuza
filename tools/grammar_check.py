import re
import sys

from lark import Lark
from lark.exceptions import UnexpectedInput
from lark.indenter import Indenter

TERMINALS = r'''
%declare INDENT DEDENT
NAME: /[^\W\d]\w*/
INT: /[0-9]+/
STRING: /"(\\.|[^"\\\n])*"/
COMMENT: /#[^\n]*/
NEWLINE: ( /\r?\n[ ]*/ | COMMENT )+
%ignore /[ ]+/
%ignore COMMENT
'''


def ebnf_to_lark(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    lines = [line.replace('::=', ':') for line in text.splitlines() if line.strip()]
    return '\n'.join(lines) + '\n' + TERMINALS


class KomajiIndenter(Indenter):
    NL_type = 'NEWLINE'
    OPEN_PAREN_types = ['LPAR', 'LSQB', 'LBRACE']
    CLOSE_PAREN_types = ['RPAR', 'RSQB', 'RBRACE']
    INDENT_type = 'INDENT'
    DEDENT_type = 'DEDENT'
    tab_len = 8


def parser(grammar_path):
    grammar = ebnf_to_lark(open(grammar_path, encoding='utf-8').read())
    return Lark(grammar, start='file', parser='earley', lexer='basic',
                postlex=KomajiIndenter(), ambiguity='resolve')


def main(argv):
    if len(argv) < 3 or argv[1] in ('-h', '--help'):
        print('usage: grammar_check.py GRAMMAR [--expect-fail] FILE...')
        return 2
    p = parser(argv[1])
    expect_fail = '--expect-fail' in argv
    files = [a for a in argv[2:] if a != '--expect-fail']
    wrong = 0
    for f in files:
        src = open(f, encoding='utf-8').read()
        if not src.endswith('\n'):
            src += '\n'
        try:
            p.parse(src)
            ok = True
            detail = ''
        except UnexpectedInput as e:
            ok = False
            detail = f':{e.line}:{e.column}\n{e.get_context(src)}{str(e).splitlines()[0]}'
        good = ok != expect_fail
        wrong += not good
        print(f"{'OK  ' if good else 'BAD '} {'parsed' if ok else 'rejected'} {f}{'' if good else detail}")
    print(f'{len(files) - wrong}/{len(files)} as expected')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

import re
import subprocess
import sys

doc = open('specs/komaji/SEMANTICS.md', encoding='utf-8').read()
out = ''
for script in ('tools/vectors/rng_vectors.py', 'tools/vectors/state_vector.py'):
    out += subprocess.run([sys.executable, '-I', script], capture_output=True, text=True, check=True).stdout
values = re.findall(r'\b(?:h|t):[0-9a-f]{32}\b|\b[0-9a-f]{64}\b', out)
missing = [v for v in values if v not in doc]
for v in missing:
    print(f'computed value not in SEMANTICS.md: {v}')
print(f'{len(values) - len(missing)}/{len(values)} computed vector values appear in SEMANTICS.md')
sys.exit(1 if missing or not values else 0)

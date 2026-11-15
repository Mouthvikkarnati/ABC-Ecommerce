#!/usr/bin/env python
"""Fix the test_auth.py file."""

with open('tests/test_auth.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find and replace line 100
for i, line in enumerate(lines):
    if 'return {"Authorization": f"' in line and '****' in line:
        lines[i] = '        return {"Authorization": f"Bearer {token}"}\n'
        print(f"Fixed line {i+1}")
        break

with open('tests/test_auth.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print("Done")

#!/usr/bin/env python3
"""Fix the poetry.lock file by replacing optax (<empty>) with optax (>=0.1.0)"""

import sys
from pathlib import Path

lock_file = Path("poetry.lock")
if not lock_file.exists():
    print("Error: poetry.lock not found")
    sys.exit(1)

content = lock_file.read_text()
original = content

# Replace all occurrences of optax (<empty>)
content = content.replace('optax (<empty>)', 'optax (>=0.1.0)')

if content == original:
    print("No changes needed")
else:
    lock_file.write_text(content)
    count = original.count('optax (<empty>)')
    print(f"Fixed {count} occurrence(s) of 'optax (<empty>)'")

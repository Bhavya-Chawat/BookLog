#!/bin/sh
# Safe to run at every start.
set -e
python scripts/fix_wrong_descriptions.py apply
if [ "$DEMO_DATA" = "yes" ]; then
    python scripts/seed_demo_users.py
fi
python scripts/sync_neo4j.py

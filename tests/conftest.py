import os
import sys

# The app reads its settings at import time; give it harmless test values and skip the
# start-up table check, so tests never touch AWS or a database.
os.environ.setdefault("AWS_REGION", "eu-west-2")
os.environ.setdefault("DB_SECRET_ARN", "arn:aws:secretsmanager:eu-west-2:000000000000:secret:test")
os.environ.setdefault("DB_HOST", "db.invalid")
os.environ.setdefault("DB_NAME", "appdb")
os.environ.setdefault("APP_VERSION", "test-version")
os.environ.setdefault("ENSURE_TABLE", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

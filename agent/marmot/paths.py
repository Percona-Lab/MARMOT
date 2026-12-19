"""Locations of the files MARMOT reads from the repository."""
import os

AGENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(AGENT)
KNOWLEDGE = os.path.join(REPO, "knowledge", "breaking-changes.json")
REQUEST_SCHEMA = os.path.join(AGENT, "schema", "request.schema.json")
REPORT_SCHEMA = os.path.join(AGENT, "schema", "report.schema.json")
TEST_CASES = os.path.join(REPO, "test-cases")

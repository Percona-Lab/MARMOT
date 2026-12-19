# Example: 3-node PXC cluster, 8.0 to 8.4

A worked example of the formats in [FORMATS.md](../../FORMATS.md). The report was written by hand, not generated: it shows what MARMOT should produce, and can serve as an expected result once the check engine exists (issue #4).

All inputs are synthetic. IP addresses use the 192.0.2.0/24 documentation range.

| File | What it is |
|------|-----------|
| [request.json](request.json) | The request (matches [request.schema.json](../../schema/request.schema.json)). |
| [my.cnf](my.cnf) | Input: node configuration with three options removed in 8.4. |
| [schema.sql](schema.sql) | Input: schema DDL with one table that has no primary key. |
| [report.json](report.json) | Output: the report (matches [report.schema.json](../../schema/report.schema.json)). |
| [report.md](report.md) | Output: the same report rendered for people. |

Every finding and step cites a Percona doc, verified with percona-dk on 2026-12-19. The unverified gotchas in [knowledge/sources.md](../../../knowledge/sources.md), such as PXB-3800, do not appear, because unverified items never go into a report.

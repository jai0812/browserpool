# Reports

| Report | For |
|---|---|
| [Simple guide](1-simple-guide.docx) | Readers with no technical background |
| [Technical report](2-technical-report.docx) | Engineers and industry readers |
| [Complete documentation](3-complete-documentation.docx) | Anyone who wants the full story, logs, decisions and tables |

The Word files are generated. Edit the Markdown in `source/`, then run `make reports`. Charts read their numbers from the published tables in [docs/results](../results). The drift-guard chart's two figures come from E10 in the [experiment log](../EXPERIMENTS.md). `data/` holds small simulated examples made by `python -m scripts.reports.examples`, and test counts from the development log.

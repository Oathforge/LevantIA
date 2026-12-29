# Input guidelines

LevantIA does not require a format, template or producer. These guidelines only
affect what can be read and how good the result can be.

## What is read

- Put the documentation of one system in its own folder under `source/`, for example
  `source/<system-name>/`. Subfolders are allowed.
- Readable formats: Markdown (`.md`, `.markdown`) and plain text (`.txt`) in UTF-8.
- Anything else (Word, PDF, spreadsheets, images, HTML) is listed as skipped. Convert
  it to Markdown first if it carries content. Originals can stay in the folder; they
  are reported, not read.
- Hidden files are ignored. Symbolic links are refused.

## What makes a better survey

The more the sources say about behaviour, the fewer open questions remain:

- who does what (people, roles, units), not only what the system stores;
- conditions and outcomes, errors and how they are handled;
- states and what moves an object between them;
- exchanges with other systems and which one is authoritative;
- volumes, frequencies, calendars;
- what is current and what is historic.

Sources organised per program or per table, very repetitive sources or sources that
are mostly field layouts are fine: the technical content is set apart and the
behaviour is regrouped by business process. They simply leave more gaps.

## What not to put in the source set

- Outputs of previous LevantIA runs.
- Secrets or credentials.
- Documentation of a different system: use another folder and another run.

## Changing the sources

A run is bound to the bytes of its source set. Adding, removing or editing a document
requires a new run.

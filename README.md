# bomforge

Bill-of-materials tooling shared by every hardware project. Projects keep their own BOM files in
their own repos; this repo holds the format, and later the tools: cost and weight roll-ups,
supplier lookups, "what changes if I swap this part", order lists.

Status: format (`FORMAT.md`) plus the project scanner below.

## Project scanner

    node src/project-scanner.js [root]

Lists every repo directly under `root` (default `/media/model-cache/github`) that has at least one
`bom/*.bom.yaml` file, and prints JSON:

    {"projects": [{"repo": "monocle-phone", "bomFiles": ["monocle-v1.bom.yaml"]}]}

There is no registry: each run scans the directory afresh, so a project-list refresh is just running
it again. A missing root prints an error to stderr and exits non-zero. The UI handlers arrive with
the bomforge tab (FF-7/7a). Tests: `node --test src/project-scanner.test.js`.

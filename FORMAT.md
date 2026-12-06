# BOM format (draft v0)

A project has two files:

1. **Options file** (`options/options.yaml`): component **slots** (what job a part does) and the
   **candidate parts** for each slot. This is the swap/experiment list.
2. **BOM file** (`bom/<name>.bom.yaml`): one line per slot with the quantity and the chosen candidate.

```yaml
# options file
slots:
  <slot_id>:
    job: what this part does
    notes: constraints
    candidates:
      - id: <candidate_id>
        part: human name / part number
        why: strengths
        against: weaknesses
        price_usd: null        # fill from a real listing, with the link
        weight_g: null
        power_mw: null
        make: print | buy   # print = exportable for printing; buy = not exported
        links: []

# BOM file
project: <name>
version: v1
units_to_build: 2
lines:
  - {slot: <slot_id>, qty: 1, choice: <candidate_id or null>, status: open|chosen|ordered|received}
```

Rules: never invent prices or weights; leave null until read from a real listing or datasheet,
and keep the link.

Export: candidates with `make: print | buy` are exportable for printing. Only `make: print`
candidates and housing pieces are included in exports; `make: buy` candidates are not exported.

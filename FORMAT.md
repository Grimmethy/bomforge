# BOM format (draft v0)

A project has three files:

1. **Options file** (`options/options.yaml`): component **slots** (what job a part does) and the
   **candidate parts** for each slot. This is the swap/experiment list.
2. **BOM file** (`bom/<name>.bom.yaml`): one line per slot with the quantity and the chosen candidate.
3. **Layout file** (`cad/<config>.layout.yaml`): where each slot's part sits in the CAD model.

## OPTIONS file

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
        model: cadforge/components/<file>   # optional, string: path relative to cadforge/components/
        dims_mm: [w, h, d]                  # optional, list of 3 numbers in mm, width/height/depth order
```

New candidate keys (both optional):

- `model:` (optional, string). Path to the part's model, relative to `cadforge/components/`.
  A candidate without `model:` keeps today's behaviour.
- `dims_mm:` (optional, list of three numbers). Overall size in millimetres as `[w, h, d]`,
  in width, height, depth order. Omit when unknown.

Example with both keys and without:

```yaml
candidates:
  - id: cam-a
    part: example camera module
    make: print
    model: cameras/cam-a.step
    dims_mm: [12, 8, 5]
  - id: cam-b
    part: example camera module, no model yet
    make: buy
```

## BOM file

The BOM format is unchanged in v1. It has no new fields.

```yaml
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

## Layout file

File: `cad/<config>.layout.yaml`, one file per configuration. It places each slot in the CAD model.
It is a layout, not a status file.

```yaml
config: <config>
slots:
  <slot_id>:
    pos_mm: [x, y, z]      # optional, list of 3 numbers in mm
    rot_deg: [rx, ry, rz]  # optional, list of 3 numbers in degrees
    parent: <slot_id>      # optional, id of the parent slot; omit for top level
```

- `pos_mm` (optional, `[x, y, z]`, millimetres). Position of the slot's part.
- `rot_deg` (optional, `[rx, ry, rz]`, degrees). Rotation of the slot's part.
- `parent` (optional, slot id). The slot this one is attached to. Omit for top-level slots.

No default is set for these keys. Omit a key when its value is unknown.

## Watch key (`watch:` in options/options.yaml)

A new top-level `watch:` key in `options/options.yaml` lists the files the watcher observes.
The watcher watches these globs:

- `options/options.yaml`
- `bom/*.bom.yaml`
- `cad/*.layout.yaml`
- `cadforge/components/**`

If the `watch:` key is missing from `options/options.yaml`, the watcher refuses to start and
reports `watch-down`.

Note: the watcher behaviour described here is implemented in a later step of this change, so
until then this section describes intended behaviour only.

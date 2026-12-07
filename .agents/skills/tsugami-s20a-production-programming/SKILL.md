---
name: tsugami-s20a-production-programming
description: >-
  End-to-end production process planning, dual-channel ($1/$2) NC program
  generation, and pre-release/first-article engineering audit for Tsugami
  S205A/S206A Swiss-type lathes. Use whenever the user asks to plan a full part
  process from a drawing, design workholding/clamping bands and machining
  allowances, generate or audit a $1/$2 Tsugami S205A/S206A production program,
  or apply the 5-step workflow, 4 process iron laws, and Swiss-lathe
  troubleshooting rules across metals.
---

# Tsugami S205A/S206A Production Programming Master Skill

Master workflow integrating drawing review, the **5-Step Production Workflow**, the **4 Process Iron Laws**, multi-material machining/troubleshooting baselines, and verified Tsugami `S205A/S206A` (`3281-LTQ0C-05`) dual-channel (`$1`/`$2`) NC rules and automated program auditing.

## Scope, Manual Revision Notice & Evidence Boundary

- **Target Machines**: Tsugami `S205A` (5-axis: `X1, Z1, Y1, X2, Z2, C1, C2`) and `S206A` (6-axis: adds `Y2` and driven back tools). **Never auto-apply** to `SS207` or other models.
- **`3281-LTQ0C-05` Revision & Tool-Numbering Conflict Warning**: Manual cover states `FANUC 0iTF Plus / 27610B~ / 23.04`, filename references serial `3001~`, and preface mentions `0i-TD`. Confirm machine nameplate, CNC controller (`0i-TF` vs `0i-TD`), and installed options before releasing any program. Note also an internal manual `T`-code mismatch: Chapter 4 (`§4.3.9.1–6`, PDF 87–103) shows the physical `S205A/S206A` layout as **`T01–T07` static `□12` OD (`T07` cutoff)**, **`T11–T15`** front ID, **`T31–T34`** back, and **`T23–T26`** cross live tools, whereas Chapter 7 examples (`§7.8`/`§7.9`) inherit legacy `T01–T03` cross / `T08` cutoff numbering. **Default new programs to the physical `T01–T07` (`T07` cutoff) comb layout** unless the shop's Step 0 T-table specifies otherwise.
- **Strict Evidence Boundary**:
  1. **Machine-Verified Rules (`3281-LTQ0C-05`)**: Axis signs, coordinate resets (`G300`/`G150`/`G310`), canned cycles, `M`-codes, `$1`/`$2` sync/pickoff/cutoff chains, RPM/capacity limits, and safety interlocks.
  2. **Empirical Shop Baselines**: Rough/finish allowances, peck ratios, starting `Vc`/`fn` by material, anti-deformation tactics, and first-article gauge SOPs. **Empirical rules NEVER override verified Tsugami machine limits or interlocks.**

## Synergy & Routing with Existing Skills

| Skill | Role | Handoff / Usage Rule |
|---|---|---|
| **`tsugami-s20a-production-programming`** (this skill) | Master E2E production workflow: drawing -> 5-step process -> clamping/allowances -> `$1`/`$2` NC generation -> automated audit & first-article plan. | Stay here for full-part process planning, dual-channel program generation, and engineering audits. |
| 18 `tsugami-s20a-*` atomic modules (`manual`, `programming`, `m-codes-sync`, `machining`, `tooling`, `workholding`, `offsets`, `specifications`, `production`, `safety`, `options`, `alarms`, `operation`, `program-io`, `maintenance`, `reference-recovery`, `installation`, `electrical`) | Grounded `3281-LTQ0C-05` manual pages with `references/index.md` and `scripts/manual.py`. | **Never duplicate** PDF pages or invent machine codes. Query edge-case G/M codes, options, interlocks, panel steps, or alarms via:<br>`python3 /Users/wanghu/.agents/skills/<module>/scripts/manual.py search "<term>"`<br>`python3 /Users/wanghu/.agents/skills/<module>/scripts/manual.py show <pdf_page>` |
| `cnc-coach` | Apprentice-style Q&A, single-segment tutoring, conceptual drawing-to-production coaching. | Hand off when the user asks for interactive step-by-step tutoring on one concept or isolated snippet rather than full production NC generation & audit. |
| `cnc-explainer` | Interactive single-operation HTML/SVG visual explanation widget (`<= 420px`). | Hand off when the user asks to visually explain ("讲解") one operation, polar/arc trajectory, or cycle. |
| `esprit-parallels-com` | 3D CAD (`build123d`) & ESPRIT 2019 CAM/COM automation. | Hand off for `.step`/`.esp` modeling or ESPRIT simulation. |

## Step 0 — Pre-Flight Intake (Ask Missing Critical Inputs First)

Before entering Step 1 for full process planning or `$1`/`$2` NC generation (skip only when auditing an already self-contained NC program or when the user explicitly asks to proceed with defaults):

1. **Extract first, never re-ask**: Read the user's drawing, notes, or snippet first and only ask for missing items that directly affect tooling, clamping, axis capability, or safety interlocks.
2. **Ask once in a single concise batch** (prefer `ask_question` multiple-choice with `(Recommended)` defaults when available; otherwise a short numbered checklist) covering missing items among:
   - **Machine & Controller**: `S205A` (5-axis) vs `S206A` (6-axis, `Y2`/driven back tools), and CNC (`0i-TF Plus` vs `0i-TD`).
   - **Material & Bar Stock**: alloy grade, bar diameter, and ground (`h7/h8`) vs standard bar.
   - **Workholding & Options**: rotary/stationary guide bushing vs non-GB mode; key options (high-pressure coolant, rigid tapping, cutoff detector, parts catcher).
   - **Process & Shop Constraints**: plating/heat-treat/post-grinding requirements, fixed shop tool-layout constraints (if any), and any ambiguous drawing tolerances.
3. **Fast-path defaults**: Always offer a "Proceed with recommended defaults" option. If the user selects it, run immediately and list all assumed machine/option premises prominently at the top of the output.

## The 5-Step Production Workflow & 4 Process Iron Laws

After Step 0 is confirmed, execute these 5 steps in strict order before writing NC blocks (details in [Workflow & Iron Laws](./references/workflow-and-iron-laws.md)):

1. **Step 1 — 审图定基准 (Drawing Review & Datum Determination)**:
   - Extract tolerances, GD&T (`◎` = diameter `2e`; `↗` = full indicator swing `Max - Min`, **never `/2`**; `⊥`; `//`), roughness `Ra` ($R_a \approx f^2/(32 r_\varepsilon)$), post-processes (plating `2t`/`4t`, grinding), and 4-block Metric/Unified threads.
   - Compute machining mid-values `(Max + Min) / 2` with directional wear bias (`OD` grows as tip wears -> bias at mid or `-0.002~0.005`; `ID` shrinks -> bias at mid or slightly above; tune via `OFFSET -> WEAR`, never alter nominal NC coords).
   - Establish Datum A/B and coordinate convention (`$1` face `Z0`, `+Z` into bar; `$2` face `Z0`, `-Z` into part; `X1`/`X2` diameter).
2. **Step 2 — 分配正/背轴面 (Main `$1` vs Sub-Spindle `$2` Allocation)**:
   - `$1`: heavy roughing, primary precision datums, front bores/threads, cross-drilling/tapping/milling (max rigidity near guide bushing).
   - `$2`: back-end facing (`0.1–0.2 mm` cutoff stock), back bores/taps, back chamfers/OD, and intermediate grooves/necks that would compromise `$1` cutoff or `$2` grip length. Verify `S205A` vs `S206A` capacity limits first.
3. **Step 3 — 规划装夹方案 (Workholding, Guide Bushing & Pickoff Plan)**:
   - Select ground bar (`h7/h8`) for GB mode; confirm GB type (`§6.2–6.6`, `§9.7–9.8`) and stroke; keep overhang minimal from GB nose.
   - Apply **Sub-Spindle Clamping Band 3 Rules**: (A) clamp only finish-turned `$1` cylinder; (B) avoid threads, `Ra <= 0.8` functional faces, or hollow thin walls (use soft/full-circle collet + reduced grip if unavoidable); (C) maintain `>= 5–8 mm` grip length and defer intermediate circlip/snap grooves on the clamping band to `$2`.
4. **Step 4 — 排序：严守四大铁律 (Sequence Under the 4 Iron Laws)**:
   - **Iron Law 1 — 先基准后特征 (Datum First)**: Finish Datum A/B and the `$2` clamping cylinder at maximum stock rigidity.
   - **Iron Law 2 — 先粗后精 (Rough Before Finish)**: Complete all heavy OD roughing and deep/rough drilling to release residual stress before finish passes.
   - **Iron Law 3 — 先刚性段后细颈/切槽 (Rigid Sections Before Necks & Grooves)**: Defer deep grooves, circlip grooves, and thin necks until rigid turning/drilling finishes (or move to `$2`), while honoring physical tool clearance (e.g., a shallow thread-relief groove precedes external threading after OD finish so the threading tool pulls out cleanly).
   - **Iron Law 4 — 主背轴工序平衡提节拍 (Dual-Channel Balance)**: Balance `$1` (`N+1` front work) against `$2` (`N` back work) with matched `M500–M699` wait codes and `Y1`/`Z2`, `X2`/`Z2` clearance.
5. **Step 5 — 定余量与双通道平衡 (Allowances, Balance & Audit)**:
   - Apply standard allowances (`0.3–0.6 mm` OD dia, `0.1–0.2 mm` face, `0.2–0.4 mm` bore dia, `0.1–0.2 mm` cutoff facing, `2t`/`4t` plating, `+0.2–0.4 mm` grinding).
   - Build the `$1`/`$2` cycle-time balance table, generate verified NC code, and finalize the 5-gauge first-article inspection & troubleshooting plan.

## Reference Modules & Tools (Load On Demand)

- **Workflow, GD&T, Allowances, Clamping & Gauges**: [workflow-and-iron-laws.md](./references/workflow-and-iron-laws.md)
- **Multi-Metal Cutting Baselines, Drilling, Tapping, Threading, Wear & Anti-Deformation**: [materials-and-troubleshooting.md](./references/materials-and-troubleshooting.md)
- **Verified Tsugami `S205A/S206A` (`3281-LTQ0C-05`) Machine & NC Rules**: [tsugami-s20a-program-rules.md](./references/tsugami-s20a-program-rules.md)
- **Deterministic Engineering Calculator & Program Auditor**: [audit_s20a_program.py](./scripts/audit_s20a_program.py)
- **End-to-End Reference Case (`SUS304` Precision Sensor Coupling Shaft)**: [sus304-sensor-shaft-e2e.md](./examples/sus304-sensor-shaft-e2e.md)

## Required Output Contract & Mandatory Self-Check

Every full production programming deliverable **must** contain three sections:
1. **5-Step Process & Clamping Plan + `$1`/`$2` Cycle-Time Balance Table** (showing mid-values, directional bias, allowances, and Iron Law justifications).
2. **Verified `$1`/`$2` Dual-Channel NC Program** (marked with required controller/option confirmations, e.g., `G83` vs explicit `G01` pecks, `M19` if `K030#3=1`, `M42` if diff-speed cutoff detector fitted).
3. **Pre-Release & First-Article Audit Checklist** (First-Article Closed-Loop `WEAR` Offset Table, 5-gauge SOP, material-specific troubleshooting checks, and `§5.1`/`§4.3.20` interlock sign-off).

Before finalizing any NC output, run the pure-stdlib auditor and confirm **0 errors**:

```bash
python3 /Users/wanghu/.agents/skills/tsugami-s20a-production-programming/scripts/audit_s20a_program.py audit --program <program_file>
```

Use `calc` subcommand (`mid`, `rpm`, `drill`, `thread`) in the same script to compute deterministic mid-values, RPM/feed caps, drill tip compensation, tap drills, and plating pre-compensation rather than mental arithmetic.

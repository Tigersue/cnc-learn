# Multi-Material Cutting Baselines, Drilling, Tapping, Threading & Troubleshooting

> **Evidence Boundary**: `§7.10.1`, `§7.10.2`, `§7.10.4`, `§7.10.5`, `§7.5.7.2`, `§7.5.8`, `§7.5.12–14`, and PDF 363 `δ1/δ2` values are verified Tsugami `S205A/S206A` (`3281-LTQ0C-05`) manual references. Shop starting `Vc`/`fn` baselines, peck ratios, and tooling strategies are empirical baselines — always verify toolmaker catalogs and machine limits before trial cuts.

---

## 1. Speed, Feed Math & Machine RPM Caps

$$n = \frac{1000 \cdot V_c}{\pi \cdot D}, \qquad v_f = n \cdot f_n$$

- **Why `1000`**: `Vc` is in `m/min` while `D` is in `mm`; multiplying by `1000` converts `m/min` to `mm/min`.
- **Tsugami `S205A/S206A` Hard RPM Caps** (`§2.8.1` PDF 37; `§7.5.12` PDF 318; `§7.5.14` PDF 325):
  - Main spindle `$1`: **`200 – 10,000 min⁻¹`**
  - Sub-spindle `$2`: **`200 – 12,000 min⁻¹`** (`10,000 min⁻¹` with front ejector, `※1` PDF 37)
  - Cross live tool (`M23`/`M24`): **`200 – 8,000 min⁻¹`**
  - Cross/back rigid tap (`G184`/`G186`): **`<= 2,000 min⁻¹`**
  - Clutch/brake-claw rotary GB: **`200 – 8,000 min⁻¹`**; Direct-drive GB: **`10,000 min⁻¹`** (table `§2.8.1` & `§9.8.2` vs text `12,000` in `§9.8.1` — cap at `10,000` unless nameplate confirms higher).

---

## 2. Tsugami `§7.10` Manual Reference vs Shop Starting Baselines

### 2.1 Manual `§7.10.1` Reference Cutting Speed Upper Limits (`7-93`, PDF 361)

**Condition**: **Uncoated/standard carbide**, unit `m/min`, **6–8 hour tool-life UPPER LIMITS** (not conservative beginner starting speeds!).

| Material | Turning `m/min` | Drill `φ1–2` | Drill `φ2–5` | Drill `φ5+` | Tapping `m/min` |
|---|---|---|---|---|---|
| Brass (黄铜) | `120–200` | `40–50` | `50–60` | `70–80` | `25` |
| Copper / Phosphor Bronze | `80–120` | `60–80` | `80–90` | `80–90` | `15` |
| Aluminum (铝) | `100–180` | `60–70` | `70–80` | `80–90` | `20` |
| Free-Machining Steel (`SUM11–24`) | `160–` | `30–40` | `30–40` | `40–50` | `12` |
| Free-Machining Steel (`SUM31–43`) | `90–150` | `20–30` | `20–30` | `30–40` | `10` |
| Carbon Steel (`S45C`) | `80–100` | `20` | `20–25` | `20–25` | `7` |
| Tool Steel (`SKS2`) | `60–80` | `15` | `15–20` | `15–20` | `6` |
| Ni-Cr Steel | `55–70` | `20` | `20–30` | `30–40` | `5` |
| Cr-Mo Steel | `55–70` | `20` | `20–30` | `30–40` | `5` |
| Stainless (`13Cr`) | `50–65` | `10–20` | `10–20` | `10–20` | `4` |
| Stainless (`18-8` / `304`) | `35–40` | `9` | `9–12` | `9–12` | `4` |

### 2.2 Manual `§7.10.4` Feed Multipliers & `§7.10.5` Depth-Scaled Feeds (`7-96–7-98`, PDF 364–366)

- **Material Feed Multipliers (`§7.10.4(1)`)**: Relative to Brass (`Copper ×0.5–0.7`, `Al ×0.9–1.0`); relative to Carbon Steel (`SUM11–24 ×1.2–1.4`, `SUM31–43 ×1.0–1.2`, `SKS2 ×0.8–1.0`, `SNC415/SCM415 ×0.7–0.9`, `SUS403 ×0.65–0.85`, `SUS303 ×0.6–0.8`).
- **Cutoff Center Slowdown (`§7.10.4(3)`, PDF 364)**: Near bar center (`X <= 2.0`), drop feed to **`<= 0.015 mm/rev` (Brass)** or **`<= 0.010 mm/rev` (Carbon Steel)** (shop rule: cut initial cutoff feed by at least **50%**) to prevent part snap-off and heavy center burr.
- **Depth-Scaled Drilling Feeds (`§7.10.5`, PDF 365–366)**: As hole depth increases from `4 mm` -> `25–40 mm`, step feed down (e.g., `Ø4` Brass general `0.08 -> 0.04 mm/rev`; `Ø4` `S45C` general `0.04 -> 0.01 mm/rev`).

### 2.3 Shop Conservative Starting Baselines (Swiss + GB + Coated Carbide + Neat Oil)

| Material Family | Characteristics & Fatal Pitfalls | OD Rough/Finish `Vc` (`fn`) | Cutoff / Groove `Vc` (`fn`) | Drilling `Vc` (`fn`) | Rigid Tap `Vc` (`G99 F=P`) |
|---|---|---|---|---|---|
| **`6061 / 7075` Al** | Soft/gummy; low speed + rough TiAlN coating causes **Built-Up Edge (BUE)**. Use **uncoated polished/DLC/PCD** sharp high-rake inserts + high `Vc` + strong oil flush. | `120–180` (`0.06–0.15`) | `80–120` (`0.03–0.06`) | `50–70` (`0.05–0.12`) | `10–18` (incl. forming) |
| **`C3604` Brass** | Fine powdery chips + edge burrs; flying dust wedges in `$1`/`$2` collet slots -> denting & runout! Use micro-chamfer/medium-high rake, air/oil wash. | `120–180` (`0.06–0.14`) | `80–120` (`0.03–0.06`) | `40–60` (`0.05–0.12`) | `12–20` |
| **`T2` Pure Copper** | **Extremely soft/sticky, long stringy chips** (opposite of `C3604`!). Use **ultra-sharp polished high-rake** tools + heavy neat-oil flush (`§7.10.4`: feed `0.5–0.7×` Brass). | `80–110` (`0.04–0.10`) | `55–80` (`0.02–0.04`) | `45–65` (`0.03–0.08`) | `8–14` |
| **`1215 / SUM24L`** | Free-cutting (`S`/`Pb`); clean chip break & bright finish. Watch flank wear consistency. | `110–150` (`0.05–0.12`) | `70–100` (`0.025–0.05`) | `30–40` (`0.04–0.10`) | `8–12` |
| **`45#` (`S45C`) Steel** | Medium toughness; **long continuous chips form bird's nests** on grooves/finish OD. Prioritize positive chipbreaker geometry. | `75–100` (`0.05–0.12`) | `55–80` (`0.025–0.045`) | `18–25` (`0.04–0.09`) | `5–7` |
| **`303` Stainless** | Free-machining stainless (`S`-added); cleaner chip break than `304`, still poorer heat conduction than carbon steel. | `60–85` (`0.04–0.10`) | `45–65` (`0.02–0.04`) | `12–20` (`0.03–0.07`) | `4–6` |
| **`304 / 316` Austenitic** | Poor thermal conductivity, sticky chips, **severe work hardening**. **NEVER rub (`DOC < rε` or `< 0.1 mm` radial) or dwell at hole bottom.** Use sharp PVD + neat oil. | `35–55` (`0.04–0.09`) | `30–45` (`0.015–0.035`) | `9–12` (HSS-Co / §7.10.1)<br>`30–45` (modern IC carbide)<br>`fn 0.025–0.06` | **`3–4`** (never overspeed!) |
| **`POM` (Acetal) Note** | Low stiffness, thermal expansion, stringy ribbons wrapping bar. Use ultra-sharp uncoated/HSS high-rake (`Vc 120–200`, `fn 0.06–0.15`), light collet grip, compressed air/oil chip clearing. | `120–200` (`0.06–0.15`) | `80–120` (`0.03–0.06`) | `40–70` (`0.05–0.12`) | `10–15` |

---

## 3. Drilling & Deep-Hole Engineering Rules

1. **Spot Drill Point Angle Rule**: **Spot drill angle `>=` twist drill angle** (prefer `120°`/`142°` spot drills). If only a `90°` spot drill is available, keep spot chamfer diameter **`< 0.7–0.8 × D_drill`** so the drill chisel edge engages first rather than chipping outer corners on the `90°` cone.
2. **Drill Tip Height Compensation** (for full straight depth `L_straight`):
   - `118°` drill: `Z_tip = L_straight + 0.30 × D`
   - `140°` carbide drill: `Z_tip = L_straight + 0.18 × D`
3. **Feed Scaling by Diameter**: Empirical `fn ≈ 0.01D – 0.025D` (`Ø1–2 mm`: `0.015–0.04 mm/rev`; `Ø3–6 mm`: `0.04–0.12 mm/rev`).
4. **Depth Thresholds & `G83` Manual Boundary**:
   - `L <= 3D`: Spot drill -> standard HSS-Co or solid carbide drill.
   - `3D < L <= 5D`: Peck drilling. Empirical peck step: **`0.5D – 1.0D`** for Al/Brass/Carbon Steel; **`0.3D – 0.5D`** for `304/316` stainless (zero dwell at bottom).
   - **`3281-LTQ0C-05` Verification Note**: `G83` appears only in the `§7.5` G-code summary table (PDF 294) with no printed `Q`/`R` syntax in the Tsugami manual (`G74` is face cutoff — never swap!). Confirm `G83 Q/R` parameter rules on the machine's `FANUC 0i-TF` controller, OR program **explicit `G01`/`W-` peck moves** directly verified in `§7.9.2` (PDF 335) & `§7.9.4` (PDF 344).
   - `L > 5D`: Internal-coolant (IC) deep-hole carbide drill + high-pressure oil (`§9.1` option, PDF 387) using the **3-Step Deep-Hole SOP**:
     1. Pilot hole `1.5D–2.0D` deep with rigid short-flute pilot drill (`angle >=` IC drill).
     2. Enter pilot hole at **low RPM (`300–500 min⁻¹`)** to prevent whipping, then ramp up RPM + open high-pressure oil once guided.
     3. Step feed down `15–20%` beyond `4D` and retract to pilot/exit as needed for chip flush.

---

## 4. Tapping, Tap Drills & `Z1` Rigid Tapping (`M29 + G84`)

### 4.1 Four Tap Types — Selection Matrix

| Tap Type | Chip Evacuation | Suitable Hole & Material | Critical Constraint |
|---|---|---|---|
| **Straight-Flute** | Local chip accumulation | Short through/blind holes in **Brass / Cast Iron** | **Never** use in deep blind steel/Al holes (packs & snaps). |
| **Spiral-Flute** | **Upward** (toward shank) | **Blind holes in Stainless / Al / Carbon Steel** | Deep flutes thin the core — limit torque/speed. |
| **Spiral-Point / Gun Tap (`先端丝锥`)** | **Forward** (ahead of tip) | **Through holes ONLY** (Steel/Stainless) | **STRICTLY FORBIDDEN IN BLIND HOLES** — packs chips at bottom & snaps instantly! |
| **Thread-Forming Tap** | **Chipless** (plastic cold forming) | Ductile **Al / Cu / Low-C Steel / select austenitic** | **Needs much larger tap drill & EP neat oil!** Brittle materials crack. |

### 4.2 60° Thread & Tap-Drill Formulas

| Feature | Formula | Production Notes |
|---|---|---|
| **External Thread** | Pre-turn OD = `D - 0.1P` ; Minor = `D - 1.3P` ; Nominal height = `0.65P` | Radial cut depth starting from `D - 0.1P` is `0.60P` (not `0.65P`!). |
| **Internal Cutting** | Actual Major = `D + 0.1P` ; Tap drill = `D - P` (alt `D - 0.9P`) | In `304` blind taps, verify ISO `6H` minor tolerance and bias drill toward upper `6H` bound (e.g., `M6` `Ø5.05–5.10` within `4.917–5.153`) to cut torque ~30%. |
| **Internal Forming** | Tap drill ≈ `D - (0.45 ~ 0.50)P` | **MUST verify exact tap-maker catalog**; never use cutting tap drill! |
| **Blind Drill Depth** | `L_straight >= L_eff_thread + (2~3)P chamfer_lead + (2~3)P chip/oil_relief` | **Plus** drill tip height (`0.30D` for `118°`; `0.18D` for `140°`)! |

### 4.3 Forming Tap 6-Step SOP

1. Ream/bore tap drill to exact catalog mid-value & pin-gauge verify; chamfer mouth `90°/120°` slightly `> D_major`.
2. Flood with **high-EP neat cutting oil** (never weak emulsion — causes cold-welding seizure).
3. Use a **rigid square-drive ER tap chuck** (forming torque is `2–3×` cutting tap; smooth collets slip!).
4. Command `G99 F = P`, start distance `>= 2P` (`3–5P` for coarse pitch/high RPM).
5. Inspect first article with GO/NO-GO + check for characteristic U-shaped split-crest groove (sharp ragged crest or tight GO => drill `+0.02–0.05 mm` larger).
6. For blind holes, choose an oil-groove forming tap and leave `+2–3P` bottom oil-relief clearance (prevents hydraulic lock).

### 4.4 Swiss `Z1` Rigid Tapping (`M29 + G84`) & Concentricity Check (`§7.5.13`, `§7.9.2(2)`)

- **Kinematics**: On `$1` front axial stations, the **tap is stationary** in the front holder while the **moving headstock (`Z1`) rotates and feeds the bar onto the tap** (`§7.5.13`, PDF 321–324; `§7.9.2(2)`, PDF 337).
- **Mandatory Rules**: Always command `G99` with `F = P` (never `G98` unless speed/feed locked); start `>= 2P` (`3–5P` coarse/deep chamfer); pre-chamfer mouth to `D_major + 0.2~0.3 mm`; cancel with `G80`. Use **rigid square-drive ER tap collet** (avoid long-stroke floating holders).
- **Tap Concentricity Check (`<= 0.02 mm`)**: Mount magnetic dial indicator on the **rotating spindle/chuck face**, slowly rotate the spindle by hand around the **stationary tap cylindrical shank**, and adjust holder X/Y offset until TIR `<= 0.02 mm`.

| Rigid Tap Symptom | Root Cause | Immediate Fix |
|---|---|---|
| **First 1–2 threads torn / chamfer chewed** | Start `< 2P`; tap eccentric (`> 0.02 mm`); no mouth chamfer `> D`. | Set start `>= 2–5P`; spindle-mounted TIR check `<= 0.02 mm`; chamfer to `D + 0.2–0.3`. |
| **Tap snaps clean after a few turns** | Wrong tap drill (cutting vs forming); **gun tap in blind hole**; round-collet slip; insufficient depth/speed in `304`. | Switch blind hole to spiral-flute + ER square-drive holder; drop `304` `Vc` to `3–4 m/min`; add tip + `4–6P` depth. |
| **GO passes, NO-GO also enters (oversize)** | Tap runout sweeping oversize; BUE welding in Al; wrong tap tolerance class. | Hold TIR `<= 0.02 mm`; add EP oil or switch Al to forming / negative-pitch-bias tap. |

---

## 5. Single-Point Thread Turning (`G92` / `G76` / `G32`)

### 5.1 Incomplete Thread Lead/Trail `δ1 / δ2` (`§7.5.7.2`, PDF 311 & PDF 363)

| Lead `P` (mm) | `600 min⁻¹` (`δ1/δ2`) | `1000 min⁻¹` (`δ1/δ2`) | `1500 min⁻¹` (`δ1/δ2`) | `2000 min⁻¹` (`δ1/δ2`) |
|---|---|---|---|---|
| `0.60` | `0.62 / 0.20` | `1.03 / 0.33` | `1.54 / 0.50` | `2.05 / 0.66` |
| `0.75` | `0.78 / 0.25` | `1.30 / 0.42` | `1.96 / 0.62` | `2.61 / 0.83` |
| `1.00` | `1.12 / 0.33` | **`1.86 / 0.55`** | `2.79 / 0.83` | **`3.71 / 1.10`** |
| `1.25` | `1.44 / 0.42` | `2.39 / 0.69` | `3.58 / 1.04` | `4.77 / 1.38` |
| `1.50` | `1.79 / 0.50` | `2.99 / 0.83` | `4.48 / 1.24` | `5.97 / 1.65` |

### 5.2 Four Causes of Chamfer Destruction & Fixes

1. **`Z_start < δ1` (Servo Accel Lag)**: Servo has not reached `F = P` before entering chamfer. **Rule**: `Z_start >= δ1 + 0.5 mm` AND `>= 2P` (e.g., `P=1.0, S1000` -> `δ1=1.86` -> start at `Z-2.5` or `Z-3.0`, never `Z-2.0` if bumping RPM to `S2000`!).
2. **Pre-Chamfer Too Shallow**: OD chamfer small end must be **`<` minor diameter** (`>= 0.8P–1.0P`); ID chamfer must be **`>` major diameter**.
3. **Z-Zero Shift or Tight X Clearance**: Re-touch Z after indexing/changing 60° insert; leave **`>= 1.0 mm` radial** clearance (`§7.9.1`).
4. **Full-Profile Overcut vs Partial-Profile Burr — "Skim-Chamfer Trick"**: Cut thread leaving `0.05 mm`, call OD/ID finish tool to lightly skim the chamfer clean, then run final `1–2` spring passes with the threading tool.

### 5.3 Single-Point Threading 6-Row Troubleshooting Matrix

| Symptom | Root Cause | Immediate Fix |
|---|---|---|
| **Double-threading / crossed pitch** | **`G96` CSS active** (`§7.5.8 Note 2`, PDF 312) or RPM/override changed mid-thread. | **Command `G97` before `G92/G76/G32`**; lock `S` & 100% overrides across all passes (check `NO.1626` if crest-matching needed). |
| **Torn flanks / tip chipping on last pass** | Constant DOC instead of decreasing DOC; straight plunge in `304`/Al causing BUE. | Follow **`§7.10.2` decreasing DOC** (e.g., `P=1.0` steel: `0.22->0.15->0.11->0.09->0.05->0.03`) + **1–2 zero-DOC spring passes**; use `G76` 29–30° flank infeed. |
| **Severe ID thread chatter / squeal** | Long boring bar overhang; off-center height rubbing heel. | Shorten overhang to minimum; use **solid carbide anti-vibration bar**; reduce DOC to `70–80%` of OD table; verify center height. |
| **Blind ID end torn / tip crash** | Insufficient undercut for `δ2` or trapped chips. | Provide **`>= 1.5P–2P` undercut** (`> δ2`), or use **back-pull threading (bottom-to-mouth)**; flush chips after boring. |
| **Taper / chatter on long OD thread** | Bar extends too far from GB; heavy radial cut bends stock. | Cut close to GB nose; reduce radial DOC per pass. |
| **Thread fails GO only near start** | Missing `M34` chamfer pullout or insufficient `Z_start`. | Enable `M34` (`§7.4(3)` PDF 282) and verify `Z_start >= δ1 + 0.5`. |

---

## 6. Four Early Tool-Wear Warnings & Five-Point Anti-Deformation Combo

### 6.1 Four Early Wear Signals & Life Control

1. **Sound**: Crisp uniform hiss turns dull, throbbing, or high-pitched squeal.
2. **Chips**: Silver/straw tight curls turn **dark blue/purple** or long uncurled ribbons (chipbreaker clogged/dulled).
3. **Surface**: Sudden burnished bright bands, edge burrs, or heavy cutoff center pip (micro-chipping).
4. **Drift Curve**: Steady `+0.002 mm/pc` growth = normal wear (adjust `OFFSET -> WEAR`). **Sudden `+0.03–0.05 mm` jump or rising taper = immediate insert index/replacement** — never chase sudden failure with offsets! Enable **`M97` part counter / CNC tool-life alert** (`§7.8`).

### 6.2 Five-Point Anti-Deformation Combo (Thin-Walled Sleeves & Slender Shafts)

1. **Rough/Finish Stress-Relief Split**: Rough OD/ID first to release cold-drawn residual skin stress before finish passes.
2. **90°–95° Lead Angle + Small `rε` (`0.1–0.2 mm`)**: Use sharp `DCGT`/`VCGT` geometry so cutting force directs axially into the GB rather than radially (`Fp`) pushing the part oval/tapered.
3. **GB & Collet Tuning (`§6.2–6.6`)**: Match ground bar to stationary/rotary/direct-drive GB per manual procedures (never guess torque/clearance).
4. **Close-to-GB Segmented Turning (`L/D > 10`)**: Keep active cut `1–3 mm` from GB face; machine slender shafts in `15–20 mm` segments or with `Z1/Z2` sync (`M221`), deferring thin necks until rigid work completes.
5. **Thin-Wall Sequence ("Bore Thick, Clamp Solid")**: On thin sleeves (e.g., `0.8 mm` wall), rough OD leaving thick wall -> drill & finish bore while OD is rigid -> finish OD with `93° rε 0.2` light pass -> clamp `$2` on solid/thickest zone with reduced grip or full-circle/soft collet.

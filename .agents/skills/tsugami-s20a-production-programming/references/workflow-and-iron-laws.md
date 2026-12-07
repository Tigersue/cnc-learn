# Workflow, Iron Laws, Workholding, Allowances & First-Article Gauges

> **Evidence Boundary**: Coordinate directions (`$1 +Z`, `$2 -Z`, `X` diameter), machine capacity limits, and guide-bushing/collet adjustment boundaries (`§6.2–6.6`, `§9.7–9.8`) follow Tsugami `S205A/S206A` (`3281-LTQ0C-05`). Mid-value targeting, allowances, clamping heuristics, and gauge SOPs are empirical Swiss-lathe engineering standards that **never override** machine interlocks or capacity limits.

---

## Step 1 — 审图定基准 (Drawing Review & Datum Determination)

### 1.1 Machining Mid-Value, Directional Bias & `OFFSET -> WEAR`

Never machine to a tolerance boundary; tool tip wear and thermal growth consume margin:

$$\text{Mid-Value} = \frac{\text{Max} + \text{Min}}{2}$$

- **OD Turning Directional Bias**: As the cutting tip wears shorter, the tool retreats from the centerline by $\Delta r$, making the finished OD **larger** by $2\Delta r$. Set first-article OD target at Mid-Value or slightly below (`-0.002 to -0.005 mm`).
- **ID Boring Directional Bias**: As the boring tip wears shorter, it retreats toward the centerline, making the finished bore **smaller** by $2\Delta r$. Set first-article ID target at Mid-Value or slightly above (`+0.002 to +0.005 mm`).
- **`OFFSET -> WEAR` Rule**: Program nominal mid-value coordinates in NC code (e.g., `X11.991` for `Ø12.00 0/-0.018`). Adjust routine trial/wear drift strictly via **`OFFSET -> WEAR`** (`磨耗`) — verify X-axis diameter mode and negative sign = cut deeper toward center before entering offset (typically apply 70–80% of delta first, re-measure, then lock). **Never alter nominal NC program coordinates for routine tool wear.**

### 1.2 GD&T Inspection & Root-Cause Reference

| Symbol | Engineering Meaning | Common Swiss-Lathe Root Causes | Measurement & Classic Trap |
|---|---|---|---|
| **◎ Concentricity** | Measured cylinder axis lies within a cylinder of **diameter** equal to tolerance (`2e`) around datum axis. | Sub-spindle pickoff off-center / chips in collet; main-sub coaxiality drift; loose GB causing bar whip. | V-block/indicator rough check, or CMM/concentricity gauge.<br>**Trap**: Treating radial eccentricity `e` as concentricity! **Concentricity is diameter `2e`** (`e = 0.01 mm` => `◎ Ø0.02`). |
| **↗ Circular Runout** | **Total Indicator Reading (TIR)** around datum axis across one full revolution (eccentricity + out-of-roundness). | Uneven collet grip / thin-wall ovality; bowed bar stock; burr on pickoff band. | Rest datum on V-block/bench centers, probe perpendicular, rotate 360°: **TIR = Max − Min**.<br>**Trap**: **NEVER divide runout by 2!** |
| **⊥ Perpendicularity** | Face is 90° to datum axis (not dished/coned). | Tool deflecting near `X0` or stopping short of center (leaving pip); un-faced cutoff end; worn tip pushing material. | Clamp/rest datum face on clean granite plate and sweep cylinder with indicator, or measure axial runout at fixed radius on bench centers. |
| **// Parallelism** | Planes or axes remain equidistant end-to-end. | Live-tool head misaligned to spindle axis or C-axis index error; long overhang bending under milling force. | Rest datum on granite plate; sweep opposite face across multiple X/Z points with height/test indicator (`Max − Min`). |

### 1.3 Surface Roughness `Ra` vs Feed & Nose Radius

$$R_a \approx \frac{f_n^2}{32 \cdot r_\varepsilon}$$

- **Key Rule**: Halving feed per revolution $f_n$ reduces theoretical $R_a$ to **$1/4$**. Improving finish requires lowering finish $f_n$ and selecting an appropriate sharp $r_\varepsilon$ (typically `0.1–0.2 mm` for Swiss slender/precision work) — do not blindly drop spindle RPM.
- **Shop Benchmarks**: `Ra 3.2` (semi-finish/drilled surfaces, visible tool marks), `Ra 1.6` (standard fit/seal grooves, smooth feel), `Ra 0.8` (bright mirror-like bearing/datum fit requiring sharp PVD/polished edge and fine finish `fn`).

### 1.4 4-Block Thread Callout Decoding

- **Metric (`M<D>×<P>-<grade><position>`)**:
  1. `M<D>`: 60° Metric, nominal diameter $D$ (mm).
  2. `×<P>`: Pitch $P$ (mm). Omitted = standard coarse pitch (`M3: 0.5`, `M4: 0.7`, `M5: 0.8`, `M6: 1.0`, `M8: 1.25`, `M10: 1.5`, `M12: 1.75`); specified = fine pitch (e.g., `M10×1.0`).
  3. `<grade>`: Tolerance grade (e.g., `6` = medium precision).
  4. `<position>` (**Case Rule**: lowercase = external shaft `g/h`; uppercase = internal hole `H`).
- **Unified (`<inch>-<TPI> UNC/UNF`)**:
  - Nominal diameter $D = \text{inch} \times 25.4\text{ mm}$ (e.g., `1/4" = 6.35 mm`).
  - Pitch $P = 25.4 / \text{TPI}$ (e.g., `20 TPI => P = 1.27 mm`).

### 1.5 Coordinate & Datum Convention (`$1` / `$2`)

- **Main Spindle (`$1`)**: Front face = `Z0`; moving into the bar stock = **`+Z`** (`§7.3`, `§7.5.10–7.5.11`).
- **Sub-Spindle (`$2`)**: Back face (after facing) = `Z0`; moving into the part = **`-Z`** (`§7.9.6–7.9.7`).
- **Radial (`X1`, `X2`)**: **Diameter mode** (`0.001 mm` min input, `0.0005 mm` min move, `§2.8.2`, PDF 41). *(Exception: `G186` `Y/V/R` uses radius mode!)*

---

## Step 2 — 分配正/背轴面 (Main `$1` vs Sub-Spindle `$2` Allocation)

1. **Assign to Main Spindle (`$1`)**:
   - Heavy OD roughing and primary precision OD/datums (supported directly by the guide bushing).
   - Front axial drilling, boring, reaming, and front rigid tapping (`M29 + G84`).
   - External single-point threading (`G92`/`G76`) and thread-relief grooves.
   - Cross-drilling, cross-milling (`G19`/`G18`), and cross rigid tapping (`M129 + G184`) where `$1` + GB provides maximum radial stiffness.
2. **Assign to Sub-Spindle (`$2`)**:
   - **Mandatory cutoff face skimming (`0.1–0.2 mm`)** to eliminate center pip/burr and guarantee total length + `⊥`.
   - Back-end center spot/peck drilling, boring, chamfering, and back axial rigid tapping (`M29 + G84`).
   - Back OD turning/chamfering (`S206A` or `S205A` static/gang back tools within reach) and back cross-drilling/tapping (`S206A` `Y2` + `G186`).
   - **Deferred intermediate grooves/necks** located on the `$2` clamping zone (e.g., circlip grooves) so `$1` turns an unbroken cylinder for `$2` pickoff.
3. **Capacity Gate (`§2.8.1`, PDF 37)**: Verify bar diameter (`φ3–φ20 mm`), max stroke, `$1` max drill/tap (`φ10`/`M10`), `$2` max drill/tap (`φ8`/`M6`), cross max drill/tap (`φ6`/`M5`), and deep-hole unit (`φ8`) before freezing allocation.

---

## Step 3 — 规划装夹方案 (Workholding, Guide Bushing & Pickoff Plan)

### 3.1 Bar Stock & Guide-Bushing Selection (`§6.2–6.6`, `§9.7–9.8`)

- **Guide-Bushing (GB) Mode**: Specify **ground bar (`h7/h8`)** to prevent GB thermal seizure (too tight) or runout/chatter (too loose). Match GB type to machine options and verify stroke (`250 mm` stationary GB; `210 mm` direct-drive rotary GB; brake-claw rotary GB — note manual lists `80 mm` in `§2.8.1` PDF 37 vs `147 mm` in `§9.8.3` PDF 401; confirm machine nameplate/spec).
- **Non-GB Option (`§9.7`, PDF 37, 399)**: Max stroke **`45 mm`**, valid only for short/stubby parts (`L/D < 3` per `§9.7.1`, shop practice `L/D < 2.5`) when machine is converted per `§6.6.3`; saves remnant stub and permits cold-drawn bar.
- **GB Adjustment Rule**: Never specify generic collet torques or GB clearances. Tune main/sub collets and stationary/rotary/direct-drive GB strictly per `§6.2–6.6` (`tsugami-s20a-workholding`).
- **Overhang Minimization**: Start cuts as close to the GB nose (`1–3 mm`) as tool geometry allows. For slender shafts (`L/D > 10`), turn in segments close to the GB face or via `Z1/Z2` sync (`M221`).

### 3.2 Sub-Spindle Clamping Band — 3 Mandatory Rules

1. **Rule A — Concentricity (Finish-Turned Band Only)**: Always clamp `$2` on an OD surface finish-turned on `$1` (never raw bar skin) to hold `◎` and `↗`.
2. **Rule B — Protect Functional Surfaces**: Never clamp on threads, `Ra <= 0.8` bearing/seal journals, or thin hollow walls. If unavoidable, require a copper/soft sleeve or full-circle non-marking collet, reduce `$2` clamping force, and clamp over a solid/thick-walled section.
3. **Rule C — Grip Length (`>= 5–8 mm`)**: Ensure an unbroken cylindrical band of at least `5–8 mm` (for micro short parts, evaluate anti-pullout support). **Defer any groove inside that band (such as a circlip groove) to `$2` after pickoff.**

---

## Step 4 — 排序：严守四大铁律 (Sequencing Under the 4 Iron Laws)

1. **Iron Law 1 — 先基准后特征 (Datum First)**: Finish-turn Datum A/B and the `$2` clamping band while the bar stock has full un-grooved rigidity.
2. **Iron Law 2 — 先粗后精 (Rough Before Finish)**: Perform all heavy OD roughing and deep/rough drilling first so cold-drawn residual stresses release and cutting vibration settles before finish turning, boring, or reaming.
3. **Iron Law 3 — 先刚性段后细颈/切槽 (Rigid Sections Before Thin Necks & Grooves)**:
   - Defer deep grooves, circlip grooves, and thin necks until rigid OD turning and axial drilling are complete (or move them to `$2`).
   - **Physical Tool-Clearance Nuance**: When external threading requires a thread-relief groove for clean tool pullout, turn the **shallow thread-relief groove AFTER finish OD turning and IMMEDIATELY BEFORE threading** (never before roughing/drilling!). Meanwhile, defer unrelated deep grooves/circlip grooves on the shaft body/clamping band to the end of `$1` or to `$2`.
4. **Iron Law 4 — 主背轴工序平衡提节拍 (Channel Balance)**:
   - Parallelize `$1` (machining part `N+1` front) and `$2` (machining part `N` back) so neither channel sits idle waiting.
   - Lock every handoff with paired `M500–M699` wait codes and respect `Y1`/`Z2` (`1103`/`1104`) and `X2`/`Z2` (`OT506`/`OT507`) interference zones.

---

## Step 5 — 定余量与双通道平衡 (Allowances, Balance & First-Article Audit)

### 5.1 Standard Machining & Post-Process Allowances (Empirical Baselines)

*(Defer to factory routing cards and heat-treat specs where available.)*

| Operation / Stage | Typical Allowance | Engineering Rationale |
|---|---|---|
| **Rough -> Finish OD** | **`0.3–0.6 mm` dia** (`0.15–0.30 mm` radial) | In stainless, never leave `< 0.1 mm` radial or `< rε` (causes rubbing & work hardening); too much causes finish deflection. |
| **Rough -> Finish Face** | **`0.1–0.2 mm` axial** | Removes roughing deflection/marks cleanly. |
| **Drill -> Finish Bore** | **`0.2–0.4 mm` dia** (`0.10–0.20 mm` radial) | Small boring bars deflect under heavy stock; too little fails to true drill runout. |
| **Cutoff -> `$2` Facing** | **`0.1–0.2 mm` axial** | Eliminates center cutoff pip/burr; locks total length & `⊥`. |
| **Pre-Plating** (thickness `t`/side) | OD **`-2t`**, ID **`+2t`**, 60° Ext Thread Pitch Dia **`-4t`** | Flank normal thickness `t` projects to $t / \sin 30^\circ \times 2 = 4t$ on pitch diameter! |
| **Pre-Heat-Treat Grinding** | OD **`+0.2–0.4 mm` dia** | Adjust per L/D and heat-treat distortion spec. |

### 5.2 Dual-Channel `$1`/`$2` Cycle-Time Balance Template

| Sync Window | `$1` Main Channel (`N+1` Front) | Est. Time (s) | `$2` Sub Channel (`N` Back) | Est. Time (s) | Wait / Bottleneck Check |
|---|---|---|---|---|---|
| `Start -> M500` | Origin/Feedout -> Face -> Rough OD -> Drill | `...` | Origin `G310` -> Skim Back Face (`0.15 mm`) | `...` | Check `Y1`/`Z2` clearance |
| `M500 -> M510` | Finish OD/Datum A -> Relief -> Thread -> Cross Drill/Tap | `...` | Spot -> Peck Drill -> Rigid Tap -> Deferred Groove -> Eject | `...` | Aim `|Σ$1 − Σ$2|` minimal |
| `M510 -> M599` | Pickoff (`M56+M53+M20`) -> Dual-Feed Cutoff -> `M57` -> Bar Check | `...` | Approach -> Clamp `M20` -> Wait Cutoff -> Retract `Z300.0 M105` | `...` | Zero unguarded unclamping |

### 5.3 Five Precision Gauges SOP & First-Article Closed-Loop Template

1. **OD Micrometer (`±0.02 mm` & tighter)**: Wipe anvils -> ratchet zero check (2–3 clicks) -> probe perpendicular using ratchet (never spin sleeve or clamp rotating part) -> measure **2 orthogonal axes (90°)** for ovality + front/mid/back for taper.
2. **Vernier/Digital Caliper (`>= ±0.05 mm`, widths, step lengths)**: Zero-check light gap -> square jaws on shoulder -> **for bores, rock jaws slightly left/right and record MAX reading** (never use caliper to pass/fail `±0.01 mm` bearing fits).
3. **Thread GO/NO-GO**: Blow chips + light oil (critical on stainless) -> **GO** must thread full length smoothly with **two fingers** (NEVER force with pliers!) -> **NO-GO** must stop within `<= 2` turns per spec/SOP.
4. **Height Gauge (Total length, step height)**: Clean granite plate and part bottom -> zero on plate -> lower probe gently without tilting/tipping small parts.
5. **Dial / Test Indicator (`↗`, `◎`, `⊥`, `//`, tap concentricity)**: Shortest overhang -> probe **perpendicular** to avoid cosine error -> `0.2–0.5 mm` preload -> rotate full 360°, read `Max − Min` (avoid snapping across grooves/keyways).

**First-Article Closed-Loop Sign-Off Template**:

| # | Feature | Drawing Callout | Mid-Value Target | Gauge | First-Article Reading | Verdict & `OFFSET -> WEAR` / Corrective Action |
|---|---|---|---|---|---|---|
| 1 | `Datum OD` | `ØD (+u / -l)` | `(Max+Min)/2` | `0.001` Micrometer (90° + taper) | `... / ...` | Pass / Enter `WEAR` `X` delta (confirm diameter sign!) & re-verify 1 pc |
| 2 | `Total Length` | `L ± tol` | `L` | Height Gauge on granite | `...` | Adjust `$2` facing `Z` wear if shifted |
| 3 | `Threads` | `M... - 6g/6H` | `D-0.1P` / tap drill | GO/NO-GO + Micrometer | `GO ok / NO-GO stop` | Check `Z_start >= δ1+0.5` / pitch-dia wear |
| 4 | `Runout / Perp` | `↗ / ⊥ ... A` | `<= tol` | V-block + Test Indicator | `Max - Min` (no `/2`) | Check collet cleanliness, GB fit, cutoff burr |

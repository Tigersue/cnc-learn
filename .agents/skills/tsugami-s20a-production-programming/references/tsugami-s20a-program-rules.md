# Verified Tsugami S205A/S206A (`3281-LTQ0C-05`) Machine & NC Rules

> **Manual Revision & Applicability Notice**: Manual cover lists `FANUC 0iTF Plus / 27610B~ / 23.04`, file metadata mentions `3001~`, and preface mentions `0i-TD`. Verify the target machine's nameplate, CNC model, and installed options before execution. **Do not auto-apply to `SS207`.** Citations use `§section, printed page (原PDF第N页)`.

---

## 1. Machine Specifications, Capacities & Known Manual Conflicts

### 1.1 `S205A` vs `S206A` Architecture (`§2.6`, `§2.8.1–2.8.2`, 2-8–2-11, 2-15 (原PDF第34–37, 41页))

| Parameter | `S205A` | `S206A` | Citation |
|---|---|---|---|
| **Control Axes** | **5-axis**: `X1, Z1, Y1, X2, Z2, C1, C2` | **6-axis**: adds `Y2` (`Z2-Y2` simultaneous) | `§2.8.1–2.8.2`, 2-11, 2-15 (原PDF第37, 41页) |
| **Back Post** | Static back tool post (`φ20 × 4`, max 39 tools total) | Driven back tool post (`AR16 × 4`, max 43 tools total) | `§2.6`, 2-8–2-9 (原PDF第34–35页) |
| **Bar Capacity** | `φ3 – φ20 mm` (sub-spindle max chuck `φ20 mm`) | Same | `§2.8.1`, 2-11 (原PDF第37页) |
| **Max Drilling / Tapping** | `$1`: `φ10` / `M10` ; `$2`: `φ8` / `M6` ; Cross (front post): `φ6` / `M5` (slot `φ30` on `T1`) ; Deep-hole unit: `φ8` | Same | `§2.8.1`, 2-11 (原PDF第37页) |
| **Spindle RPM Limits** | `$1`: `200–10,000 min⁻¹`<br>`$2`: `200–12,000 min⁻¹` (`10,000` w/ front ejector `※1`)<br>Cross live tool: `200–8,000 min⁻¹` (`G184`/`G186` `<= 2,000 min⁻¹`) | Same | `§2.8.1`, 2-11 (原PDF第37页); `§7.5.12/14`, 7-50, 7-57 (原PDF第318, 325页) |

### 1.2 Guide-Bushing Strokes & Internal Manual Conflicts (Verify On-Machine!)

| Guide-Bushing Option | Max Stroke | Max RPM | Internal Manual Conflict / Verification Note |
|---|---|---|---|
| **Stationary GB** | `250 mm` | `10,000 min⁻¹` (`$1`) | Consistent across `§2.8.1` (PDF 37) and `§9.8.3` (PDF 401). |
| **Direct-Drive Rotary GB** | `210 mm` | **`10,000` vs `12,000 min⁻¹`** | `§9.8.1` text (9-14, 原PDF第400页) states `12,000 min⁻¹`, whereas `§9.8.2` spec table (PDF 400) & `§2.8.1` (PDF 37) state **`10,000 min⁻¹`**. Cap at `10,000 min⁻¹` unless nameplate confirms higher. |
| **Brake-Claw Rotary GB** | **`80 mm` vs `147 mm`** | `8,000 min⁻¹` | `§2.8.1` (2-11, 原PDF第37页) lists **`80 mm`**, whereas `§9.8.3` diagram (9-15, 原PDF第401页) shows **`147 mm`**. Verify machine stroke before programming `> 80 mm`. |
| **Non-GB Option (`§9.7`)** | `45 mm` | `$1` limit | `§9.7.1` (9-13, 原PDF第399页) states `L/D < 3`; `§2.8.1` (PDF 37) confirms `45 mm` max stroke. |
| **Front Comb `T`-Station Numbering (`Ch.4` vs `Ch.7`)** | `□12 × 7` OD (`T01–T07` vs `T04–T08`) | — | **`§4.3.9.1/2/3/5/6` (`4-32–4-48`, PDF 87–103) & `§4.3.11` (`4-80`, PDF 135)** show physical `S205A/S206A` comb **`T01–T07`** (`T07` = cutoff/stopper), front ID **`T11–T15`** (`$1`) / **`T41–T45`** (`$2`), back **`T31–T34`**, and right-side cross live **`T23–T26`**. **Chapter 7 examples (`§7.5`, `§7.8`, `§7.9.1/3/6`)** inherit legacy numbering (`T01–T03` cross live, `T04–T08` OD with `T08` cutoff). **Default to physical `S205A/S206A` `T01–T07` (`T07` cutoff) for new production programs unless shop T-table dictates otherwise.** |

---

## 2. Coordinate Systems, Origin Resets & `G50`/`G96` Rules

1. **Axis Units (`§2.8.2`, 2-15 (原PDF第41页); `§7.3`, 7-5–7-8 (原PDF第273–276页))**:
   - `X1`, `X2` are programmed in **diameter** (`0.001 mm` min input / `0.0005 mm` min move).
   - `$1` end-face `Z0`, `+Z` into bar; `$2` end-face `Z0`, `-Z` into part (`§7.9.6–7.9.7`, PDF 346–355).
2. **`$1` Origin Reset & Z Setting (`§7.5.10–7.5.11`, 7-46–7-48 (原PDF第314–316页))**:
   - Start `$1` with `G300 X_ Z_ T_;` followed by `G150 Z_;` (e.g., `G150 Z-0.1;` for `0.1 mm` facing stock).
   - **If `X` is commanded in `G300`, `T` is mandatory** (omitting `T` triggers `3010 T X ERROR`, `§7.5.11` PDF 316).
   - **Never use `G50 Z_` / `G50 W_` after `G300`** to set `$1` Z work origin — use `G150 Z_` (`§7.5.10`, PDF 314).
3. **`$2` Origin Reset (`§7.5.11`, 7-49 (原PDF第317页))**:
   - Command `G310 Z_ T_;` (typically `G310 Z300.0 T9900;`). **`Z` is mandatory** (omission triggers `3011 T Z ERROR`).
   - **`T` in `G310` is restricted to `T9900` or `Y2` stations (`T31–T34`)**; any other `T` triggers `3000 T COMMAND ALARM` (`§7.5.11`, PDF 317).
4. **Constant Surface Speed (`G96`/`G97`) & `G50` (`§7.5.6`, 7-39 (原PDF第307页); `§7.5.8`, 7-44 (原PDF第312页))**:
   - **`G96` is valid on `$1` (Main Spindle) ONLY** (`§7.5.8 Note 1`, PDF 312). Never command `G96` in `$2`.
   - Always precede `G96` with `G50 S_` (max RPM clamp; active only during `G96`, inactive during `G97`).
   - **Disable `G96` with `G97` before threading** (`§7.5.8 Note 2`, PDF 312).
   - Temporary tool-stickout coordinate shifts use `G50 U_ W_;` and **must be cancelled by opposite-sign `G50 U_ W_`** (`§7.5.6`, PDF 307).

---

## 3. G-Code, Feed Mode, Arc/Nose-R & Rigid Tapping Quirks

| Code / Pair | Verified Tsugami `S205A/S206A` Behavior & Constraint | Citation |
|---|---|---|
| **`G90`/`G92`/`G94`** | Turning (`G90`), Threading (`G92`), and Facing (`G94`) **canned cycles** — NOT milling absolute/IPM switches! `M34`/`M35` enable/disable `G92` chamfer pullout. | `§7.5` (7-25–26, PDF 293–294); `§7.4(3)` (7-14, PDF 282) |
| **`G83` vs `G74`** | `G83` = front peck drill (appears in `§7.5` table ONLY; `Q`/`R` format unprinted in `3281-LTQ0C-05` -> **verify `0i-TF` syntax on machine OR use explicit `G01`/`W-` pecks per `§7.9.2`/`§7.9.4`**). `G74` = **face cutoff/grooving** — never swap! | `§7.5` (7-25–26, PDF 293–294); `§7.9.2` (7-67, PDF 335); `§7.9.4` (7-76, PDF 344) |
| **`G99` vs `G98`** | `G99` (mm/rev) is power-on default; **illegal when spindle/live-tool is stopped** (`Note 1`). `G98` (mm/min) is for live-tool milling; **`F` MUST NOT contain a decimal point** (`Note 2`, e.g., `F80`, never `F80.0`). | `§7.5.9` (7-45, PDF 313) |
| **`G02` / `G03`** | Arc direction follows Tsugami tool-post diagrams; rear post `T21–T23` is programmed assuming `T04–T08` state (`G68`/`G69` mirror available). | `§7.5.4` (7-31–32, PDF 299–300); `§7.5` (PDF 293) |
| **`G41` / `G42`** | Follows `+Z` (`G41`, workpiece on tool right) vs `-Z` (`G42`, workpiece on tool left) feed direction, and facing outer->inner (`G42`) vs inner->outer (`G41`), paired with virtual nose `T` (`1–8`) per front-post (`T04–T21`) / ID (`T31–T34, T43–T47`) diagrams; cancel with `G40`. | `§7.5.5` (7-34–35, PDF 302–303) |
| **`G19` -> `G18`** | `Y1-Z1` arc milling (`G19`) **must explicitly restore `G18`** after cutting (`Note 2`). | `§7.9.3(5)` (7-75, PDF 343) |
| **`M29 + G84 + G80`** | Axial rigid tapping (`$1` or `$2`). Requires `G99`, `F = P`, `P` integer ms dwell (e.g., `P500` for `1 µm` spec = `0.5 s`), cancelled by `G80`. | `§7.5.13` (7-53–56, PDF 321–324); `§7.9.2(2)` (7-69, PDF 337); `§7.9.7(2)` (7-87, PDF 355) |
| **`M129 + G184`** | Front cross rigid tapping (option). `M129 S_ Q_` (`S <= 2000`; **`Q0` for `T01`/`T03`, `Q-1` for `T02`**). Preceded by **`M50 + G28 H0`** (+ optional `M82`) and followed by **(optional `M83` +) `M51`**. `G184 X(U)_ R_ Q_ F_`: `X/U/R` are **diameter**, **must be `G99`**, **`Q` and `F` MUST carry decimal points** (`Note 2`). | `§7.5.12` (7-50–52, PDF 318–320); `§7.9.3(2)` (7-72, PDF 340) |
| **`M129 + G186`** | Back cross rigid tapping (`S206A` `Y2`, option). Same `M129 S_ Q_` (`S <= 2000`, `Q0`/`Q-1`). `G186 Y(V)_ R_ Q_ F_`: **`Y/V/R` are RADIUS coordinates (`Note 1`)**, **must be `G99`**, **`Q` and `F` MUST carry decimal points (`Note 2`)**. | `§7.5.14` (7-57–59, PDF 325–327) |

---

## 4. `T`-Code Provenance & Tool-Change Rules

- **Format (`§4.3.11`, 4-77 (原PDF第132页); `§7.7`, 7-62 (原PDF第330页))**: `T□□○○` (`□□` = tool/station number; `○○` = X/Y/Z offset `01–99`, `00` cancels offset).
- **Physical `S205A/S206A` Tool-Comb vs Chapter 7 Legacy Example Numbering** (verify machine/shop T-table in Step 0 and **never mix both conventions in one program**):
  - **Physical `S205A/S206A` Layout (`§2.6`, 2-8–2-9 (PDF 34–35); `§4.3.9.1–6`, 4-32–4-48 (PDF 87–103); `§4.3.11`, 4-80 (PDF 135) — DEFAULT for new production programs)**:
    - **Static `□12 × 7` Front OD Comb (`T01–T07`)**: Turning, grooving, threading, and **`T07` cutoff/stopper** (note `§4.3.9.1` PDF 87–92 explicitly diagrams `T01–T07` upward, `T07` as bottom OD cutoff/bar-stop station).
    - **Front ID Block (`5 × φ22`)**: **`T11–T15`** (`$1` main) / **`T41–T45`** (`$2` paired ID stations, `§4.3.9.5` PDF 101).
    - **Back Post (`4 × φ20 / AR16`)**: **`T31–T34`** (`§4.3.9.6` PDF 103).
    - **Right-Side Cross Live Tools (`AR16`)**: **`T23–T26`** (`§4.3.9.3`, 4-38 (原PDF第93页)).
  - **Chapter 7 Legacy Manual Examples (`§7.5`, `§7.8`, `§7.9.1/3/6`, PDF 299–350 — supported for auditing older programs/examples only)**:
    - Legacy template assigns **`T01–T03`** (`ER16 × 3`) to front cross live tools (`T01`/`T03` `M129 Q0` CW, `T02` `M129 Q-1` CCW per `§7.5.12`/`§7.9.3(2)`), **`T04–T08`** (`T08` cutoff) + **`T18–T21`** to static OD turning/grooving/threading, and rear/opposite post **`T21–T23`** per `§7.5.4` (PDF 299).
- **Other Verified Station Ranges**:
  - `§4.3.11` (PDF 132) offset-eligible ranges: `T01–T09`, `T11–T19`, `T21–T23`, `T31–T38`, `T41–T49` (cross holders also reference `T23–T26` in `§4.3.9.3`).
  - `§7.4(9)` & `§7.9.4` (7-22, 7-76, 原PDF第290, 344页): Deep-hole examples use `T91`, `T92`.
  - `§7.5.11`, `§7.8`, `§7.9.6` (PDF 317, 331, 346): `$2` pickoff/origin uses `T99` (`T9900` / `T9999`).
- **Hard Prohibition (`§7.7`, 7-62 (原PDF第330页))**: **NEVER combine a `T` code with `M00` or `M01` in the same block.**

---

## 5. `M`-Codes, Dual-Channel Sync & Pickoff / Cutoff Chain

### 5.1 Program Frame & Core `M`-Codes (`§7.4`, 7-9–7-24 (PDF 277–292); `§7.8`, 7-63 (PDF 331))

- **Start / End**: `$1` calls `$2` via **`M9****`** (e.g., `M90002` calls `O0002` — NOT standard `M99` subprogram return); `/M61` (bar feeder torque ON); `G300` + `G150` (`$1`), `G310` (`$2`); `M500–M699` (200 paired wait codes — must match 1-to-1 in identical order across `$1` and `$2`); `M95` -> `/M92` -> `M96` (bar-end check/change in `O9002`); `M97` (part counter); `M30`.
- **Coolant Trap (`§7.4(1) Note 4`, 7-13 (原PDF第281页))**: **`M05` stops the spindle AND turns coolant OFF!** Always re-issue `M08` (or `/M08`, `M13`, `M14`) before subsequent cutting.
- **Collets & Spindles**: `M10`/`M11` (`$1` chuck close/open); `M20`/`M21` (`$2` chuck close/open); `M103`/`M104`/`M105` (`$2` CW/CCW/stop); `M23`/`M24`/`M25` (front cross live tool CW/CCW/stop); `M50`/`G28 H0`/`M82`/`M83`/`M51` (`C1` index & brake).

### 5.2 Verified Pickoff & Cutoff Chain (`§7.4(5)`, 7-16–17 (PDF 284–285); `§7.8`, PDF 331; `§7.9.6`, 7-78–82 (PDF 346–350))

1. Wait pair (`M504`/`M595`): `$1` indexes cutoff tool (`T0707` on physical `S205A/S206A` comb per `§4.3.9.1`, or legacy `T0808` per `§7.8`) and positions `X1`/`Z1`; `$2` opens collet (`M21`), starts matching direction (`M103`/`M104`), positions `Z2` standby.
2. Wait pair (`M596`/`M505`): `$1` activates **`M56`** (spindle speed sync ON), optional **`M54` + `G04`** (phase sync, nested inside `M56..M57`), and **`M53`** (main & sub speed-arrival confirm).
3. `$2` feeds to pickoff `Z` -> **`M20`** (`$2` collet close; **never execute `M11`/`M21` while `M56..M57` is active!**).
4. `$1` cuts off with **dual-feed slowdown** (`G99 G01 X2.0 F...` -> `X-2.0 F<=0.015` per `§7.10.4(3)`), optional **`M42`** (differential-speed cutoff detect, option, PDF 350).
5. `$1` closes sync: (optional **`M55`** +) **`M57`** (spindle sync OFF).
6. **Post-cutoff Wait Pair (`M597`/`M506`)**: **Only AFTER `M57` and matched wait** does `$2` retract `G00 Z300.0 M105 T0` (`§7.8`, PDF 331).

### 5.3 Multi-Axis Sync Distinction (`§7.4`, 7-12, 7-19–23 (PDF 280, 287–291); `§7.9.5`, PDF 345)

- **`M221`/`M222`/`M220`**: `Z1`/`Z2` synchronous turning (`M222` stops `Z1`; issued in both `$1`/`$2` in single blocks; no `$2` motion during active sync).
- **`M231`/`M230`**: `X1`/`X2` mixed control (deep-hole `$1` program commanding `X2` stations `T91`/`T92` + `Z1`; issued in both `$1`/`$2` in single blocks).
- **`M251`/`M250`**: `Z1`/`Z2` superimposition control (`§7.4` table, PDF 280). Do NOT treat sync, mixed, and superimposition as synonyms.

---

## 6. Safety, Interference & Auto-Run Interlocks (`§4.3.20`, `§5.1`, 4-102–5-1 (原PDF第157–164页))

- **Never bypass interlocks, door switches, or blind-modify PLC/CNC parameters.**
- **Key Interlocks**:
  - Stopper position (`1105`, `K030#0`, `D4500–D4512`, PDF 157–158).
  - Program top (`M19` required at program top **when `K030#3=1`**, else `1106 PROGRAM TOP ALARM`, `§4.3.20(2)`, PDF 158–159).
  - Front ejector retract (`1099`, `K030#5`, PDF 159).
  - **`Y1`/`Z2` Front-ID vs Sub-Spindle Interference** (`1103`/`1104`, `K031#2/#3`, `D4524`/`D4528`, PDF 160–161).
  - **`X2`/`Z2` Sub-Spindle vs Back-Post Interference** (`OT506`/`OT507`, `K031#4`, `D4532`/`D4536`, PDF 162–163).
- **`§5.1` Auto-Run Prerequisites (PDF 164)**: Front door closed; `MEM` mode; zero alarms; cutoff/stopper tool selected at start; feed/jog overrides at **`100%`**; bar feeder torque **ON**; bar stock loaded; **`WARM UP` OFF & `BLOCK SKIP` OFF**.

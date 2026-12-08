# DEBRIS-O: M1's full force model as a cft program on the CPU, or the largest part of it that fits (the plan)

The plan of round DEBRIS-O in cft-debris, written by the project's lead. **Draft 6, 2026-12-07,** answering plan-verifier-O's findings on drafts 1, 2, 4 and 5, and correcting the lead's slip 17 in draft 3 (see "What changed from draft 1"). Logan has not yet seen it.

Labels as in earlier rounds:
- **MEASURED:** a run's own output, with its log.
- **COMPUTED:** arithmetic from labelled inputs.
- **READ:** a named record, with its place.
- **READ (relayed):** a message from cft-fp256's lead, filed verbatim in the ledger's `relayed\`. It is the sender's word, and cft-debris has not checked it.
- **ESTIMATE**, with its basis and its range; **BELIEVED**; **INFERRED.**

**Names.** "M1" is the C propagator in `src\`. "The program" is a force model written as a cft program, as in DEBRIS-I. This round may build two programs, **F** and **S** ("The design" §4).

## The question, in Logan's words

- **His goal** (2026-11-12): "a simulation capable of realtime (or slightly faster) simulation on a consumer card, so a 24x7 sim could run on a local box here for long run tests, validating itself with the open datasets update intervals, scaling tracked objects as the main scaling parameter presumably. High performance cards like the MI300X could then be used for higher density or faster/concurrent runs"
- **v1.0** (2026-12-01): at 14:44:48, "What is still missing before we are ready for a v1.0 release?"; at 14:51:04, "Draft it, aim for the full M1 model on the card, the results of that can dictate how many objects and which formats."
- **The plan to v1.0** (ledger `plans\v1.0.md`), approved at 15:03:11 with its nine defaults: "Approve defaults". Its round 2 is this one, "DEBRIS-O: M1's full model as a cft program, on the CPU", as DEBRIS-I did for the reduced model, with the compile probes first, route A if the full model fits and route B if it does not. Its decision 2 says each round's own plan still comes to Logan before dispatch. This is that plan.
- **The round's timing:** on 2026-12-04, "*DEBRIS-O will be delayed until Monday of next week"; on 2026-12-07 at about 04:00, "Its Monday morning, go ahead and start prepping for todays work beginning at 6, will we likely be able to release a v1 this week?"
- **Carried from earlier rounds:** the cft route and certificates built for, not implemented (2026-11-12); the higher precisions kept as a use case for cft-fp256 (2026-11-12); the box's CPUs open to this project, the U50 withheld (2026-11-16).

## What DEBRIS-O is for

v1.0's definition (its item 1) starts with M1's full force model, written as a cft program: gravity to degree 20 from EIGEN-6C4, the Sun and the Moon from DE421, drag in M1's 28-band exponential atmosphere, and radiation pressure with a conical shadow. DEBRIS-I's program carries all of it but two parts: degree 7 instead of 20, and no radiation pressure. DEBRIS-O answers four questions:
1. **Q-O1, the fit:** does the full model compile within `hip:N`'s largest depth, 2,048 slots? If not, what is the highest degree that compiles with radiation pressure and M1's 28 bands, at depths 2,048 and 512, and what do their scratch counts predict for 1,024?
2. **Q-O2, correctness:** are the programs it builds bit for bit with cftc's reference interpreter, and within tolerances fixed here of M1 set to the same forces? These are DEBRIS-I's gates, with radiation pressure's parts added.
3. **Q-O3, the price:** their rates on the box beside M1's, and, for a program short of the full model, its gap to the full model.
4. **Q-O4, the clock:** do DEBRIS-J's and DEBRIS-M's card timings carry the slow monotonic clock that DEBRIS-N found in `cft-gpu`?

It does not touch a card, WSL or `hip:N`. The card's measurement of these programs is DEBRIS-P's.

## What DEBRIS-O starts from

### DEBRIS-I's program and its probe (READ, `studies\DEBRIS-I-build.md` and `studies\DEBRIS-I-report.md`, as committed at `a3beff9`)

- **The program** (degree 7, M1's 28 bands, no radiation pressure) is written by `tests\i_gen.py` with every data value a `param` or `lane param` of default 0. Its sources hold no number but 0, 1 and h = 15.
- **Its manifests** at `sw:512` (MEASURED there, `compiles.tsv`):

| source | format | instructions | bank (params + consts + routine words) | scratch (state + lane params + spills) |
|---|---|---|---|---|
| degree 7 | binary64 / binary256 | 19,362 / 19,758 | 403 / 425 (312 + 6 + 85 / 107) | 378 (7 + 203 + 168) |
| degree 8 | binary256 | 21,134 | 485 (372 + 6 + 107) | 400 (7 + 203 + 190) |

- **Its compile times:** its programs compiled at `sw:512` in 8.3 to 18.8 s of wall time, and its part systems in 0.6 to 2.5 s (READ, `studies\debris-i\compiles.tsv`, 34 rows). Its binary256 compiles took 1.31 to 1.40 times as long as its binary64 ones.
- **Its layout:** the bank holds the gravity tables (222 values at degree 7), the 84 band values and 6 scalars, 312 params. The lanes hold DE421's 111 coefficients with their lengths and starts, the frame's 85 values and `bc`, 203 lane params.
- **Its probe of degree 20, I6:** "cftc on the degree-20 program, with the gravity tables as 1,548 lane params (1,751 in all), for `sw:2048`, was stopped by PID at the lead's cap of 20 CPU-minutes. It ran 1,191.7 CPU-s; it had neither compiled nor refused, and had written nothing." Its box route cannot work: the box's cftc refuses exp without mpmath.
- **The model gap** (MEASURED there, M1 alone, I3's 64 objects, median / largest at 24 h): the program's forces against the full model, 343 / 2,312 m; degree 7 against 20, 347 m median; radiation pressure off against on, 4.0 / 18.6 m.
- **Its gates I0 to I5 passed;** C13 failed as specified; I6 was not determined. I5's rates on the box, in object-seconds a second at W = 1 / 18 / 36: 4,632 / 64,332 / 59,732 at binary256, and 7,278 / 101,958 / 92,573 at binary64.
- **Its code,** MIT and reusable with a note: `tests\i_gen.py`, `i_vals.py`, `i_run.c`, `m1i.c`, `build_i.sh`, `i_harness.py`, `i_lib.py` and `i_analyze.py`. `m1i.c` already sets M1's switches by `--model prog` or `full`, `--nmax`, `--srp` and `--bands`. Its `kern` holds I2's parts, not the shadow's (`tests\m1i.c`:366 to 369).
- **Its sample:** the 64 objects of I3, drawn from DEBRIS-H's seed and listed in the ledger's `debris-i\i3_sample.tsv`. I3's day ran to 2026-11-19 22:50 TDB (READ, `studies\DEBRIS-I-build.md`:91).

### cft-fp256's answers of 2026-12-01 (READ (relayed), `relayed\2026-12-01-cft-fp256-lead-answers-v1-round-1.md`, at their main `be0653be`)

- **The bank holds 512 params and constants on every device.** "The words of the routines cftc inlines (division, root, the math library's eighteen, your asin and acos among them) live in the same 512".
- **No tables or constant blocks;** "Lane params are the only per-lane route".
- **A larger bank** stays "a planned item with no date". They quote Logan's word of 2026-11-16: "Keep 512 for now, plan for expansion in the future".
- **Degree 20 as lane params not finishing its compile** "is also recorded as the compiler's, with no date".
- **`hip:N`'s largest depth is 2,048,** unchanged since `9e8ff270`: "a lane of more than 2,048 passes the checker and is refused at open on hip:N".
- **Since `9e8ff270`,** nothing changes what DEBRIS-I's program compiles to, unless its source names pow, powr, pown, rootn or compound. They have not compiled DEBRIS-I's own source at both commits.
- **`hip:N`'s lanes a launch** (relayed 2026-11-17 and 2026-11-18, READ in `studies\DEBRIS-I-plan.md`): 2,048 at depths 256 and 512, 1,008 at 1,024 and 504 at 2,048.

### M1's radiation pressure (READ, `src\m1_physics.h` and `src\m1_consts.h`)

- **`ph_shadow_geom`** (line 810) computes the shadow's geometry before its inverse trigonometry. **`ph_srp`** (line 829) is "cannonball radiation pressure with a conical shadow", "its four cases computed for every lane and selected". It calls `k_asin` twice and `k_acos` three times (lines 838 to 840, 867 and 868).
- **Its select** takes the cases in its "order of precedence: sunlit, umbra, annular, penumbra" (line 828). ν in the penumbra is 1 less the overlap's share, with no clamp (lines 874 to 877). Its geometry, `ph_geom` (line 781), has roots and divisions and no inverse trigonometry.
- **The force:** a = ν P_SUN (AU/|d|)² (Cr A/m) d/|d|, with d = r − r_sun (READ, `studies\DEBRIS-E-build.md`:114). The constants are R_EARTH, R_SUN, AU and P_SUN: R_EARTH is "6378136.3" m and P_SUN "4.56e-6" N/m² (`src\m1_consts.h`:36 and 39). Each object's `cram` is its Cr A/m. The penumbra's share divides by π A², with M1's 100-digit π (`src\m1_consts.h`:30; `src\m1_physics.h`:872).
- **`m1_vt` exposes both kernels,** `shadow_geom` and `srp` (`src\m1.h`:182 to 185).
- **M1's radiation pressure was held to Orekit** in E6: "radiation sunlit within 1.3e-15 relative (1e-9)" (READ, `studies\DEBRIS-E-build.md`:31).
- **Its edges amplify small differences.** In DEBRIS-E, with the C library's asin and acos, "the radiation-pressure kernel's outputs (the acceleration and ν) differed in 12 of 10,000 lanes at binary64, by up to 1.2e10 ulps, while `asin` and `acos` themselves are within 0.84 ulps" (READ, `studies\DEBRIS-E-build.md`:41).
- **Both sides' asin and acos are correctly rounded.** M1's cft kinds call libcft's `cft_asin` and `cft_acos`, "correctly rounded" (READ, `src\m1_ops_cft.h`:12), and its native kinds route them to libcft when `cr_transc` is set (`src\m1.h`:125; `m1i`'s `--cr`). A routine cftc compiles "decides its last bit in the lane", and marks the lane where its test cannot (READ, cft-fp256's `docs\LANGUAGE.md`:529 to 535, at `9e8ff270`).
- **`--cr` is off unless given** (`tests\m1i.c`:584 and 636). DEBRIS-I's I3 and I5 ran M1's native64 without it (`tests\i_harness.py`:1748 and 2011), on a model with no asin or acos.
- **DEBRIS-I's parts matched M1 exactly:** for its parts (a) to (d) and (f), "the part systems equal M1's kernels bit for bit at binary64, binary128 and binary256, with 0 values differing, against cft64 and native64 alike" (READ, `studies\DEBRIS-I-build.md`:112).

### DEBRIS-J's and DEBRIS-M's clocks (READ, `tests\`, as committed)

- **DEBRIS-J:** `j_run.c` reads CLOCK_MONOTONIC for its timings (line 224). `j_harness.py` times each process's wall time with `time.time()` (lines 302 to 335), which reads the wall clock.
- **DEBRIS-M:** `m_screen.c` says "Due times are read on CLOCK_REALTIME, durations on CLOCK_MONOTONIC" (line 27), and `m_gsvc.py`'s clock is `time.time()` (line 80). So M's pacing was judged on the wall clock (INFERRED from the code).
- **DEBRIS-N found** that `cft-gpu`'s CLOCK_MONOTONIC ran slow against its wall clock: in n1, 5,427.4 s of wall time against 5,224.9 s of monotonic time, and "The wall clock was stepped forward 2 to 3 s at a time, about every 30 s" (READ, `studies\DEBRIS-N-build.md`, lines 121 and 125). Its cause is not isolated.
- **Their records** are in the ledger's `debris-j\` and `debris-m\`.

### The machines this week (READ, the TimeSheet at 2026-12-07 04:03, and again at 04:54)

- **The box** is free of standing windows on weekdays from 07:45 to 18:00. S003 holds it `shared` on the nights of Monday to Thursday, "others may share, at low priority", and S004 from Friday 18:00. cft-fp256's lead holds it `shared` today from 07:50 to 09:30 (B0703). Tuesday's day has no booking on it.
- **The desktop:** cft-fp256's parcel G3E holds it `shared` today from 09:00 to 16:30 (B0696), and their verifier VG3E on Tuesday from 09:00 to 16:30 (B0706).
- **No card** is used by this round. The cards and `nvidia-box` are cft-fp256's on Tuesday from 09:00 to 16:30 (B0704, B0705, B0707 and B0708).

## The design, and why

**1. The full model.** DEBRIS-I's program, with two parts added:
- **degrees 2 to 20** of the field, by DEBRIS-I's form;
- **radiation pressure with the conical shadow,** as `ph_shadow_geom` and `ph_srp` compute it: the four cases for every lane, then the select, with asin twice and acos three times, in M1's order where the program can keep it. `cram` is a lane param. P_SUN, AU, R_SUN, R_EARTH and π are params, π from M1's 100-digit string, since the sources hold no number but 0, 1 and h.
- **The sum** is M1's: (((((central + harmonics) + Sun) + Moon) + drag) + radiation pressure).
- **Everything else is DEBRIS-I's:** rk4 at 15 s with t in the state, one-hour blocks in segments of 40 steps, the frame's polynomial form, DE421's series as lane params, and every value filled by the driver, correctly rounded at the run's format.

**2. Where the values ride.** The bank's 512 slots hold params, consts and the routines' words alike (relayed). Lane params ride in each lane's scratch, after the state.
- **The generator's layout argument** places each group of values in the bank or in the lanes: the gravity tables, the bands, radiation pressure's constants and the scalars.
- **At depth 2,048, with the field as lane params** (COMPUTED from I6's counts): the full model's lane params are 1,751 + 1 (`cram`) = 1,752. With the state's 7 slots, 289 slots are left for spills. DEBRIS-I's programs spilled 168 at degree 7 and 190 at degree 8. So whether the full model fits 2,048 turns on its spills, and only the compile can settle it.
- **At depth 512, with the field in the bank:** degree 8 used 485 of 512 bank slots without radiation pressure. plan-verifier-O's own compiles put radiation pressure's cost in the bank at about 65 routine words and 4 params at binary256 (MEASURED by it, `filed\DEBRIS-O-plan-verifier-O-report.md` in the ledger), and π adds a param. So in DEBRIS-I's layout degree 7 would need about 495 bank slots, and degree 8 about 555 (COMPUTED). Moving the bands' 84 values to the lanes frees 84 bank slots for 84 scratch slots.

**3. O0, the probes, first.** A measurement with no pass condition. Its configurations are fixed now. Each compile records the source's and image's SHA-256, cftc's command, its CPU time by cycles, and the manifest's counts, or the refusal by cftc's name, or "not determined" at its cap. Every program in O0 carries radiation pressure and the 28 bands.
- **(a) The full model** at `sw:2048`, with the field as lane params, at binary64. It starts first, as one process, under decision 4's cap.
- **(b) The depth of 2,048,** at binary64, with the field as lane params and the bands in the bank, as (a):
  - **the anchor,** degree 8, capped at 10 CPU-minutes. DEBRIS-I's degree 8 compiled at binary256 in 17.5 s at `sw:512`, with the field in the bank, and its degree 20 ran 1,191.7 CPU-s at `sw:2048`, with the field as lane params, without an outcome. The anchor tells the degree's share in that from the layout's and the depth's together. It cannot tell the layout's from the depth's (a limit);
  - **then a bisection** between L = 8 and U = 20, each compile capped at 30 CPU-minutes. It compiles the degree halfway between, rounded down: compiled raises L to it, and refused or not determined lowers U to it. It stops when U = L + 1, after 4 compiles, or when (a) compiles. From 8 and 20, 4 compiles reach U = L + 1 on every path (COMPUTED);
  - if the anchor is refused or not determined, (b) stops there, and no F comes from it: the higher degrees would only take longer (INFERRED).
- **(c) The depth of 512,** with the field in the bank, at binary256 first, whose routine words are the most, each compile capped at 10 CPU-minutes:
  - degrees 7 and 8, in two layouts: L1, the bands in the bank, as DEBRIS-I's; and L2, the bands as lane params;
  - if degree 8 compiles in a layout, degree 9 in it, then 10, while each compiles: at most 2 compiles more;
  - then the highest degree compiled, at binary64, binary128 and binary32, in its layout.
  - DEBRIS-I's compiles at `sw:512` took at most 18.8 s, so a cap of 10 minutes is over 30 times the longest.
- **The depth of 1,024 is not compiled.** For each degree (b) compiled, and on route A for the full model, the hand-off states whether its scratch's counts fit 1,024 slots, as a prediction for DEBRIS-P (BELIEVED: a program's scratch does not depend on the depth it is compiled for while it fits, because its spills come from the register allocation, not from the depth). The anchor's spills, beside DEBRIS-I's 190 at degree 8, show whether they move with the layout.
- **What the probes settle:** whether the full model fits 2,048 slots; the highest degree shown to compile at 2,048 and at 512; how the compile's time grows with the degree; and, by prediction, the highest at 1,024.

**4. The route, fixed now.** Only a compile that compiled shows that a degree fits. Refused and not determined both leave it unshown, and each is reported as it came.
- **Route A:** (a) compiles. **Program F** is the full model, at `sw:2048`. Its binary128 and binary256 compiles follow under decision 4.
- **Route B:** (a) is refused, or not determined at its cap. **Program F** is the highest degree (b) compiled. Its binary128 and binary256 compiles follow, each capped at twice the CPU time of its binary64 compile, and at least 10 CPU-minutes: DEBRIS-I's binary256 compiles took 1.31 to 1.40 times its binary64 ones at `sw:512`. That the ratio holds at `sw:2048` is INFERRED.
- **Program S** is the highest degree (c) compiled at binary256, at `sw:512`, where `hip:N` runs its full 2,048 lanes a launch. If L1 and L2 reach the same degree, S takes L1, DEBRIS-I's layout.
- **Every other case:**
  - a format of F or S that is refused or not determined is reported, and that program's gates run at the formats that compiled. If F has neither binary128 nor binary256, the lead tells Logan before O4;
  - if (b) compiled no degree, F is not built;
  - if F's degree is not above S's, only S is built;
  - if (c) compiled degree 7 in neither layout, S is not built, and the lead asks Logan whether to build S at a lower degree or to keep DEBRIS-I's program, degree 7 without radiation pressure, as the program at 512. In DEBRIS-I's gap, degree 7 against 20 moved positions by 347 m median in a day, and radiation pressure by 4.0 m, so a degree lost may cost more than radiation pressure gains (INFERRED);
  - if neither F nor S is built, phase 1 ends after O0 and O-C, and the lead brings Logan O0's records.
- **While (a) runs,** DEBRIS-O builds S and route B's F. If (a) then compiles, F becomes the full model; route B's F is set aside with its records, and the lead is told before F's gates run again.
- **Why two programs:** DEBRIS-P measures how many objects each carries on the card, and Logan fixes v1.0's model, size and formats from those numbers (v1.0's decision 5). F is the nearer to the full model; S runs four times as many lanes a launch as a program at depth 2,048 (relayed). Which carries more objects in real time is P's to measure (decision 3 lets Logan build one only).

**5. The gates:** DEBRIS-I's, carried to each program built, with radiation pressure's parts added.
- **O1, the pin and the builds:** DEBRIS-I's I0. M1's equality across libcft's two archives is not repeated: the archive and `src\` are unchanged since I0 showed it, and O1 checks both by hash.
- **O2, against the definition:** DEBRIS-I's I1, for S at four formats and F at three (§11).
- **O3, part by part against M1's kernels:** I2's parts (a) to (f), and two new ones: (g) the shadow's geometry and (h) radiation pressure with the shadow.
- **O4, a day against M1:** I3, with M1 set to each program's forces, radiation pressure on.
- **O5, the authorities through the program's route:** I4, through O's part systems.
- **O6, the rate on the box:** I5, for each program, with M1 at each program's forces and at its full model, in one window.
- **O7, the gap:** M1 alone, at each program's forces against its full model, for a program short of it.

**6. Holding radiation pressure to M1** (O3 (g) and (h)).
- **The parts:** (g) is `ph_shadow_geom`'s outputs, the sines of the Sun's and the Earth's apparent radii and the cosine of their separation; (h) is `ph_srp`'s ν and acceleration. Both sides read the same inputs from one file: the state, the Sun's position and `cram`.
- **The inputs:** I2's 1,000 states and the test seed's 64, and at least 100 states built in each of the shadow's regions, sunlit, penumbra and umbra, between 100 and 40,000 km above R_EARTH.
  - Of the penumbra's 100, 20 lie between 2^-12 A and 2^-10 A from an edge. At least 10 of each of the three regions lie outside the band below, each at least 2^-24 A from every edge.
  - **On the edges and the axis:** at least 10 inputs lie on each of the penumbra's two edges, C = A + B and C = B − A, and at least 10 on the shadow's axis, C = 0, in the umbra and in the annular region, each to mpmath's 100 digits. Rounded to the run's format, such an input moves off its edge, by about 2^8 units of 2^-53 in x/A at binary64 from the state's rounding alone (plan-verifier-O's second re-check). So (C − x)/B lands within rounding of 1, but x/A and A² − x² reach their bounds only by chance. These inputs test ν where its formula is most sensitive; the clamps are tested by the lane's invalid flag, below.
  - 20 more are built in the annular region, where the Sun's disk looks larger than the Earth's: at 1.5 to 3 million km from the Earth, near the shadow's axis, each inside the band. A exceeds B only beyond about 1.36 to 1.41 million km, with the Earth's distance from the Sun (COMPUTED from M1's R_SUN, AU_M and R_EARTH, the object's distance from the Sun being the Earth's plus its own), so no other input reaches that region.
  - Every input lies at least 100 km above R_EARTH. The script asserts the counts, the altitudes, and each input's region and place against the band, before the data.
  - The inputs are per-object data, built ones included, and stay in the ledger's `debris-o\`. The repository's logs carry their hashes.
- **The band.** A, B and C are the Sun's and the Earth's apparent radii and their separation, and x = (C² + A² − B²)/(2C), as `ph_srp` computes them (READ, `src\m1_physics.h`:838 to 868).
  - A penumbra input is inside the band when both of the penumbra's acos arguments, x/A and (C − x)/B, lie in [−1 + 2^-30, 1 − 2^-30].
  - An input of another region is inside it when C lies at least 2^-30 from A + B, B − A and A − B.
  - An input's distance from an edge is |C − e|, in radians, for the edges e = A + B, B − A and A − B.
  - The script places each input in mpmath at 100 digits, before the data.
- **The criteria,** component by component, and for ν:
  - (g), for every input: |program − M1| ≤ 2^-200 × the part's largest magnitude over the inputs at binary256, and 2^-80 at binary128, on I2's basis. The shadow's geometry has no inverse trigonometry, so the edges do not amplify it;
  - (h), for every input inside the band: the same with 2^-190 and 2^-70, on the basis below.
  - At binary64 the differences are a measurement in ulps, as I2's were.
- **Outside the band,** for every input at least 2^-24 A from every edge, at every format, asserted:
  - every output of both sides is finite;
  - where mpmath at 100 digits puts the input in the sunlit region, ν is exactly 1 on both sides, and in the umbra exactly 0; elsewhere, each side's ν lies within 2^-4 of mpmath's.
  - These catch a wrong region test or select. In the penumbra they do not reach the clamps: at 2^-24 A from an edge, the arguments of acos and of the root lie far inside their domains at binary64 and wider. The clamps are tested by the lane's invalid flag, below.
  - At 2^-24 A, at least 2^-31.8 rad, rounding cannot carry an input across an edge at binary64. C's rounding error is under 2^-40 rad for the built inputs, even if cos C carried 1,000 units of 2^-53 (COMPUTED in the lead's checker: acos's slope, 1/sin C, is at most 7.6 near an edge at 40,000 km).
  - ν is not clamped, and near an edge its rounding at binary64 is at most about 2^-6 (COMPUTED to first order in the lead's checker: 1,000 units of 2^-53 in (C − x)/B move its acos by at most √(2 × 2^-43) = 2^-21, which the middle term scales by at most 2^14.9). Hence 2^-4.
  - The differences are reported with the arguments, with no criterion on their size. Bit for bit is expected here too, and every value differing is reported with its input, as a finding for verifier-O rather than a failure: outside the band, a correct program that cannot keep M1's order may differ. DEBRIS-E's 1.2e10 ulps at binary64 shows why the edges need this.
  - Any other input nearer than 2^-24 A to an edge is reported with no criterion.
- **On the edges and the axis,** at every format, asserted: every output of both sides is finite, and ν on each side lies in [−2^-4, 1 + 2^-4].
  - These test ν where its formula is most sensitive, and the selects at the regions' boundaries. A correct program meets them at every format: near an edge ν's rounding is at most about 2^-6 at binary64, on the bound above.
  - On the axis, cos C lands within rounding of 1, and its clamp acts where it rounds above 1. A NaN in C fails every region's test, so the penumbra's arm is selected and ν is NaN.
- **The lane's invalid flag** is asserted clear, at every format, on every input of (g) and (h), in the program's lanes.
  - cft raises each operation's IEEE flags at every node, selected or not, as a sticky OR (READ, cft-fp256's `docs\LANGUAGE.md`, lines 361 and 1641, in the archive at `9e8ff270`). A select picks its arm, so a NaN in the arm not selected never reaches ν, but it does raise invalid (READ, plan-verifier-O's second re-check: in cftc's interpreter at binary64, with the clamps removed, ν was unchanged and the lanes' flags gained bit 0, which it read as invalid).
  - The penumbra's arm is computed in every lane. On every sunlit and umbra input at least 2^-24 A from an edge, it takes x/A, (C − x)/B and A² − x² past their bounds (COMPUTED in the lead's checker: there |C − B| > A, so |x| > A, (C − x)/B > 1 and A² − x² < 0), by at least 2^12 units of 2^-53, from 100 to 40,000 km (COMPUTED there too). So a missing clamp on any of the three raises invalid on every such input, and the assertion catches it. Each of the two regions has at least 10 such inputs outside the band alone.
  - A correct program raises invalid on no input: every argument of asin, acos and the root is clamped or inside its domain, and the only invalid operation left is 0/0 in x at C = 0 with A = B, where no input lies.
  - cos C's clamp acts only where cos C rounds above 1, on or near the axis, so a missing one is caught only where that happens (a limit).
  - DEBRIS-O names the flag's bit, and where each side reports it a lane at a time, from LANGUAGE.md and libcft's headers, before the data.
- **C-O6,** at binary256: (h)'s part system compiled with x/A's clamp removed must fail the invalid-flag assertion on the sunlit and umbra inputs. cftc refuses a value left unused (`unused`), so the plant keeps the clamp's `select` and gives it identical arms, as plan-verifier-O built it in its third re-check.
- **The selects' order cannot be tested.** Their conditions are disjoint: sunlit needs C ≥ A + B, the umbra C ≤ B − A, and the annular region C ≤ A − B. The umbra and the annular region meet only at C = 0 with A = B, where both give ν = 0. So every order gives the same ν.
- **The basis for (h)** (COMPUTED, and recomputed by the lead's checker):
  - In the penumbra, ν = 1 − (A² acos(x/A) + B² acos((C − x)/B) − C y)/(π A²), with y = √(A² − x²) (READ, `ph_srp`). Its middle term reaches B²/(π A²) of ν's scale: at most 2^14.9, at 100 km and the Earth's aphelion (COMPUTED from M1's R_SUN, AU_M and R_EARTH).
  - Inside the band, acos amplifies a difference in its argument by at most 2^14.5 (COMPUTED: 1/√(1 − x²) at x = 1 − 2^-30), and neither side's choice of region can change.
  - Suppose each side's A, B and C differ by at most 32 units of 2^-237 of their own size, and x by 32 units of B: a margin over the about 20 operations before them. Then ν differs by at most about 2^-201, and about 2^-77 at binary128 (COMPUTED to first order). The acos at (C − x)/B carries nearly all of it.
  - So 2^-190 leaves 11 bits, and 2^-70 leaves 7, for orders the program cannot keep. A wrong term, constant or sign moves ν or the acceleration by far more.
- **Expected: bit for bit.** Both sides' asin and acos are correctly rounded, and DEBRIS-I's parts matched M1 exactly. O3 reports the count of values differing, and (g)'s largest differences in units of 2^-237 of each value, as a check on the basis's premise.
- **Controls,** at binary256. Each script asserts, before the data, that its plant moves its part by at least 2^20 times the criterion:
  - C-O1: P_SUN scaled by (1 + 2^-100) must fail (h) on the sunlit inputs;
  - C-O2: R_SUN scaled by (1 + 2^-100) must fail (h) on the penumbra inputs;
  - C-O3: R_EARTH scaled by (1 + 2^-100) must fail (g).

**7. Holding a day to M1** (O4). I3's sample, start and tolerances: T_round(p, n) + T_frame, positions with S = 7e6 m and T_frame = 1e-3 m, velocities with S = 8e3 m/s and T_frame = 1e-6 m/s.
- **M1 is set to each program's forces:** central, degrees 2 to N, the Sun, the Moon, drag with 28 bands, and radiation pressure on, with `frame` = 1 and DEBRIS-H's table.
- **M1's native64 runs with `--cr`** here, in O3 and in O7, so that its exp, sin, cos, asin and acos are libcft's, correctly rounded (`src\m1.h`:125). DEBRIS-E's 1.2e10 ulps at the shadow's edges came with the C library's asin and acos.
- **The tolerances still hold** with radiation pressure (INFERRED):
  - With the same arguments, the two sides' correctly rounded asin and acos agree, and §6 bounds ν's difference inside its band. Outside it, within a tiny distance of a shadow edge, ν can differ by more.
  - At binary64, under §6's premise, a stage would have to land within about 2^-31 rad of an edge for its ν to move a day's position by I3's tolerance (COMPUTED in the lead's checker, for `cram` up to 1 m²/kg). A stage in the penumbra lands that close with a chance of about 2^-23 (COMPUTED: that distance over the penumbra's half-width A). O4's day holds a few thousand such stages (ESTIMATE: 64 objects, about 30 crossings a day each, 1 or 2 stages in each), so the chance that any does is about 2^-12.
  - At binary128 and binary256, T_frame (1e-3 m) carries the gate.
  - O4 asserts its criterion as I3 did, and reports each object's stage nearest a shadow edge, its distance from the edge, and its share of the tolerance.
- **Controls,** at binary256. Each fails as specified when at least one component of one object's position or velocity, at one compared boundary, passes I3's criterion:
  - C-O4: M1 with radiation pressure off, against each program. Radiation pressure moves positions by 4.0 m median in a day at degree 7 (DEBRIS-I), far over T_frame;
  - C-O5: M1 at degree N − 1 against the program at degree N, as C12 did.
  - **Each control's margin** is judged on the box's full run, the 24-hour day, and asserted in its script before the program's data: its plant's effect in M1 alone at cft256 (radiation pressure off against on; degree N − 1 against N; for C-O5b, degree 7 against N) passes 10 times I3's criterion for at least one object at one compared boundary. Each of these M1 runs is in O4's full run.
  - **A control whose margin is not met** is reported void, never passed. If C-O5 is void for a program above degree 8, C-O5b is judged in its place under the same rule: M1 at degree 7 against the program at degree N. O4's full run holds that M1 run at cft256 for every program above degree 8. When S is at degree 7, S's own M1 run is it: every program carries radiation pressure and the 28 bands, so S's forces differ from F's only in the degree. Otherwise the full run adds it, one run that serves F and S both: S may be at degree 8, 9 or 10, or not built. Degree 7 against 20 moved positions by 347 m median in a day (DEBRIS-I). The gate's blindness to degree N's own terms is then reported as a limit.
  - **O4's desktop test,** 8 objects for 2 hours, carries no control. It is a functional test only.

**8. O7, the gap,** for each program short of the full model. A measurement with no pass condition, M1 alone, at native64 with `--cr` and cft64, on I3's 64 objects:
- M1 at the program's forces against M1's full model (degree 20, 28 bands, radiation pressure, `frame` = 1);
- the median and largest position difference at 1, 6 and 24 hours, with its radial, along-track and cross-track parts, and by perigee band.
- This is the number route B brings Logan (v1.0's decision 3). No figure from it is called an error of either side.

**9. O-C, the clock check.** A measurement with no pass condition, from the ledger's records only. Wherever a record gives one span on both of `cft-gpu`'s clocks, CLOCK_MONOTONIC and the wall clock, the factor is the ratio of the two:
- **DEBRIS-J:** each of J2's timed processes, j_run's monotonic time against `j_harness.py`'s wall time. A process's wall time includes its set-up, so the factor comes from a regression over the runs' lengths, whose form is fixed in the script before the result is computed.
- **DEBRIS-M:** its G tracks' pieces, wherever their records carry a span on both clocks: monotonic durations against due times or stamps on the wall clock.
- **Its uncertainty:** `cft-gpu`'s wall clock moved in steps of 2 to 3 s (DEBRIS-N), so a span shorter than about 300 s carries 1% or more (COMPUTED: 3 s over 300 s).
- **Reported:** each factor with its uncertainty; J2's X and DEBRIS-M's call times corrected where a factor departs from 1 by more than its uncertainty; and, where no record carries a span on both clocks, "not determined", with that limit.
- **What the records hold** (plan-verifier-O's reading of their formats): J2's log carries both clocks for each run; DEBRIS-M's `attempts.tsv` holds wall-clock stamps and `call_max_ms` only. So M's factor may be not determined, unless another of M's records carries a monotonic span.

**10. O6, the rates.** I5's form on the box, in one `sensitive` window: each program at binary64, binary128 and binary256 on 1, 18 and 36 workers, each worker a 64-lane batch of DEBRIS-H's seed; M1 at each program's forces at native64, cft64, cft128 and cft256; and M1's full model at cft256, so that route A's ratio divides like by like in one window. Foreign load over 2% voids a run, and worker 0's final states hash equal across the worker counts.
- **M1's kinds are I5's** (`tests\i_harness.py`:2011): native64 runs without `--cr`, as in I5, so that its rates compare with I5's. A rate is not an agreement, and O4 holds the agreement with `--cr`.
- **Durations:** each configuration's steps are fixed in O6's script from a calibration on the desktop, used for durations only, as DEBRIS-I's was (`studies\DEBRIS-I-build.md`:209). Each run with one worker aims at 70 s at the desktop's rate, as I5's did (`tests\i_harness.py`:2013).
  - I5's 21 runs on the box took 3,204.4 s in all, 67.0 to 356.8 s each, and none was voided (READ, `studies\debris-i\box\logs\box_i5.001.log`). At their mean, O6's 45 runs take about 114 minutes before their set-up (COMPUTED), which leaves about an hour of the window for runs voided and run again.
  - If the window ends first, the runs left are reported not run, and the lead books a second `sensitive` window of at most 1 hour for them (decision 5).

**11. Formats:** binary64, binary128 and binary256 in every gate; binary32 in O2 only, as in DEBRIS-I, and for S only. F is not compiled at binary32: that compile could cost as much as its binary64 one, for a format no gate past O2 uses.

**12. What DEBRIS-P needs from this round:** each image and bank with its manifest, depth and features; the driver; every boundary state of O4 at each format; the marks; and O0's records, with the prediction for 1,024.

**13. Certificates:** built for, and not implemented (Logan, 2026-11-12).

## The cost

**The desktop** (ESTIMATE), in CPU-minutes by cycles, with the caps that bound its compiles. The rest of phase 1 has no cap; the message to the lead at 240 is its control.

| part | cap | expected | at the caps |
|---|---|---|---|
| O0 (a): the full model at binary64 | decision 4's, 240 | 240, if not determined | 240 |
| O0 (b): the anchor, and up to 4 bisection compiles | 10, and 30 each | 10 to 90 | 130 |
| O0 (c): up to 6 compiles at binary256, then S's other 3 formats | 10 each | about 3 | 90 |
| F's binary128 and binary256, on route B | twice F's binary64 compile, each, and at least 10 | 0 to 85 | 120 |
| the part systems: 8 a program, at each format | none | about 5 | about 5 |
| the rest of phase 1 | none | 80 to 150 | 150 |

- **(a) sits beside phase 1's budget,** under decision 4, and so do route A's wider formats.
- **(c)'s and the part systems' basis:** DEBRIS-I's programs compiled at `sw:512` in 8.3 to 18.8 s, and its part systems in 0.6 to 2.5 s (READ, `studies\debris-i\compiles.tsv`).
- **F's other formats:** up to 2.8 times F's binary64 compile, at DEBRIS-I's ratios of 1.31 to 1.40, so up to 85 if that compile takes 30 (COMPUTED).
- **(b)'s and F's ranges are wide** because the deep compiles are the unknown: DEBRIS-I's degree-20 compile ran 1,191.7 CPU-s without an outcome.
- **The rest's basis:** DEBRIS-I's phase 1 used 56.5 CPU-minutes by cycles for one program, and its interpreter cost about 0.055 CPU-s a lane-step at degree 7 (READ, DEBRIS-I's report and build report). At degree 20 a program's interpreter runs would cost about 2.5 times that a lane-step (INFERRED: the instructions grew by 1,376 from degree 7 to degree 8 at binary256, about 23 for each of the 60 values the field gained, and the field holds 1,548 values at degree 20 against 222 at degree 7). O2 runs 8 lanes a format for a program deeper than `sw:512`, to hold its cost.
- **So phase 1's budget is 360 CPU-minutes beside (a)** (decision 6), against about 100 to 335 expected and about 495 with every cap reached and the rest at its estimate's top. DEBRIS-O messages the lead before passing 240. The lead then lets it run on, cuts by decision 6's order, or asks Logan.
- **Phase 2:** under 30 CPU-minutes.

**The box** (ESTIMATE):
- O1's box build, about 10 minutes;
- O4's full run, about 2 hours, 1.5 to 2.5, with 18 runs at once. Its runs, each over 64 object-days: each program at three formats; M1 at four kinds at each program's forces; the controls' M1 runs at cft256, C-O4's and C-O5's for each program, and C-O5b's when S is not at degree 7; and, on route B, O7's runs of M1's full model at native64 with `--cr` and at cft64.
  - M1 at cft256 carried 4,332 object-seconds a second on 36 workers in DEBRIS-G's G4 (READ, `studies\DEBRIS-G-build.md`:56), so a day of 64 objects takes about 21 minutes at that rate (COMPUTED: 64 × 86,400 / 4,332 s).
  - On route A the runs sum to about 112 minutes of the box's 18 workers (COMPUTED in the lead's checker), from M1's full model at G4's rates on 18 workers (READ, `studies\DEBRIS-G-build.md`:52 to 56), and S's program and M1 at S's forces at I5's (READ, `studies\DEBRIS-I-build.md`:168 to 174), with M1's native64 with `--cr` at the full model's rate and F's program at 2.5 times S's cost (INFERRED, as for the desktop above). M1's full model at cft256, its two controls' runs included, is about three fifths of it.
  - C-O5b's run adds about 4 minutes, and O7's on route B about 8. One batch of 8 objects of M1's full model at cft256 takes about 39 minutes alone (COMPUTED: 8 × 86,400 / 299 s, G4 at W = 1), so no order of the runs makes the whole shorter;
- O6, up to 3 hours in one `sensitive` window: up to 45 runs, about 2 hours at I5's durations (§10), and a second window of at most 1 hour if runs are left.

**No card, no download and no CelesTrak request.**

## The timeline

| when | who | what |
|---|---|---|
| Monday 2026-12-07, early | the lead | this plan, its checker and plan-verifier-O |
| Monday, on Logan's word | the lead | Phase 0 and the dispatch |
| Monday into Tuesday | DEBRIS-O, phase 1 | O0 first, then the generator, the values, the part systems, O1 to O3, O5, O-C, O4's desktop test, the stage and the hand-off, beside cft-fp256's G3E today and VG3E on Tuesday, both `shared` on the desktop from 09:00 to 16:30 (B0696, B0706) |
| Tuesday, from 07:45 | the lead | O1's box build, O4's full run, and O6 in a `sensitive` window booked in the day: about 5 hours (ESTIMATE), so phase 1 hands off by Tuesday 11:00 |
| Tuesday into Wednesday | DEBRIS-O, phase 2; verifier-O | the marks' replay, O4, O6 and O7's analysis, and the report; the verification |
| Wednesday | the lead | the merge, merge-check-O and the round's record; the push on Logan's word; on route B, the gap and a drafted request to cft-fp256 for Logan |

DEBRIS-P's plan follows O's merge.

## The shape

| who | job | model | when |
|---|---|---|---|
| the lead (this session) | Phase 0; every box run, its staging and its bookings; files each message; the merge and the round's record | Opus | throughout |
| plan-verifier-O | check this plan before Logan sees it | Sonnet | now |
| DEBRIS-O | phase 1: O0, the generator, the values, the part systems, O1 to O3, O5, O-C, O4's desktop test, the stage and the hand-off; phase 2: the replays, O4, O6, O7 and the build report | Opus (decision 1) | after Logan's approval |
| verifier-O | disconfirm the build, its gates, the box's records and O-C | Sonnet (decision 1) | when DEBRIS-O reports |
| merge-check-O | check any narrowing the lead makes at the merge | Haiku | after verifier-O, if the lead narrows anything |

## Phase 0: the lead, before dispatch

1. **Logan's decisions,** recorded verbatim.
2. **The archive:** `tools\cft-fp256-9e8ff270.tar`, DEBRIS-I's, reused, with its SHA-256 (`7814576d…`) checked again.
3. **Ledger files:** `DEBRIS-O.md` and `verifier-O.md`, headers only, and the folder `debris-o\`.
4. **The TimeSheet:** a desktop `notice` for phase 1. The box's runs are short work, or booked when longer; O6's window is booked `sensitive`, in the day, after the hand-off.
5. **cft-fp256's lead is not asked anything.** This round runs their archive's code on cft-debris's own machines only.
6. **Dispatch,** as below.

## Dispatch

- **The prompt:** a dispatch note and the agent's brief, followed verbatim by three sections of this plan: "Dispatch", "Rules every brief carries" and "READY". A script writes the prompt from this file. After dispatch, `dispatch\check_prompts.py` checks the prompt against the harness's transcript.
- **The test escalation:** each agent sends one as it starts:
  - it writes `test escalation from <name>` in its own ledger file;
  - it sends the same words to the lead (SendMessage to `main`);
  - the lead replies "received" and records the round trip in `lead.md`.
- If no test escalation arrives within ten minutes of a dispatch, the lead reads that agent's ledger file and says so in `lead.md`.
- **DEBRIS-O runs in two phases:**
  - Phase 1's final message is its **hand-off.**
  - The lead files it and runs the box's work in this order: O1's box build, with its control first; O4's full run; O6 in its window.
  - If a box run fails, the lead resumes DEBRIS-O with the failing log. DEBRIS-O fixes it on the desktop and hands off again.
  - When the box's records are in place, the lead resumes DEBRIS-O for phase 2. Phase 2's final message is DEBRIS-O's report.
- **Ending its turn ends an agent's run,** and its final message becomes its report or hand-off. A later message from the lead resumes it.

## Rules every brief carries

These come from three places: Logan's standing rules (carried from cft-fp256 and cft-rebound, 2026-09 to 2026-11), canonical ParcelRound, and the rulings of rounds DEBRIS-B to DEBRIS-N.

- **The ledger** is `C:\Users\logan\source\repos\cft-debris-ledger\`.
  - One file per author, append only: this round adds `DEBRIS-O.md` and `verifier-O.md`. Correct an entry by appending beneath it.
  - Every heading's time comes from `date`, never from memory.
  - Read `lead.md` before starting, before resting anything on another study's number, and before the final report. Verifiers read `lead.md` only, and the files it points them to.
  - **Escalation:** write the entry first, then message the lead (SendMessage to `main`). Never end your turn to wait, except at the end of a phase. No agent messages another session.
  - Write an entry only when it would change another agent's work or the lead's, never for progress.
  - **Scratch:** your own folder, `C:\Users\logan\source\repos\cft-debris-scratch\<name>\`. Read no other agent's scratch.
  - **Data kept out of the repository:** `cft-debris-ledger\debris-o\`, for every output that names an object or holds a state.
- **Read-only, except your own outputs and scratch.**
  - cft-rebound, cft-fp256 and the TimeSheet are other sessions' live repositories. Read their files; in git, use only `git -C <repo> log` and `git -C <repo> show`. Never write in them, never run `git status` there, and never run a bare `git stash`.
  - In the TimeSheet you may run `timesheet.py check` and `list`, which only read.
  - cft-fp256 is Apache-2.0. Extract and build its archive only in your scratch.
  - In cft-debris, write only where your brief says. Commit nothing: the lead commits after verification.
- **The repository is public and MIT.**
  - Every source file you write carries a header naming cft-debris and the MIT licence.
  - Copy no third-party source or data into the repository: no cft-fp256 code, no image or bank, no gravity, DE421 or Earth-orientation values, no frame table, no GP data. The generated sources carry every such value as a parameter with a default the source states without data.
  - **Per-object data stay out of the repository.** Logs in the repository name objects only by their index in DEBRIS-H's seed, and carry hashes, counts and aggregates, never a state.
  - **No machine's address or home path** goes in the repository: write a run's root as `<root>`, and keep any log that names one in the ledger, with a copy for the repository that does not.
  - This project's own earlier code is MIT, and may be reused with a note of where it came from.
- **No downloads, installs or package managers, and no requests to any data service.** CelesTrak in particular: no agent requests it. This round's files are in the downloads, the ledger's `tools\`, `debris-h\` and `debris-i\`. If another file would settle a question, ask the lead; each file needs Logan's approval.
- **No GPU, WSL, card or box.**
  - **amd-arc-box is the lead's.** No agent connects to it. Every run there is the lead's, in its bookings, from commands you hand it. Code meant for the box builds and runs on the desktop too, and scripts that run on the box use Python 3.12's standard library only.
  - No WSL distro, card or `hip:N` device is opened by anyone in this round. The RTX 4070 is never used.
- **Keys:** this round uses no keys and signs nothing. Never look in `~/.ssh`.
- **Timings: none on the desktop.** The desktop is shared, and desktop runs are functional tests. A compile's CPU time by cycles is recorded as its cost, not as a rate. The round's rates are the box's, from the lead's runs in O6's window. O6's calibration on the desktop fixes its runs' durations and nothing else, as DEBRIS-I's did.
- **At most 4 processes at once on the desktop,** counting every child process you start, a long compile included.
- **A pause asked by cft-fp256's lead** reaches you from the lead. Start no new process on the desktop until the lead says. A process already running goes on unless the lead says to stop it; a compile stopped so is recorded not determined, with the reason.
- **CPU budget** means the CPU time of the processes you start on the desktop, counted by cycles: `QueryProcessCycleTime` through Python's `ctypes`, divided by 2.5e9 cycles a second (BELIEVED), with `GetProcessTimes` beside it. DEBRIS-I's `tests\i_lib.py` does both, and may be reused.
- **Long jobs:** run them through the Bash tool, in the foreground with a timeout of at most 600000 ms or with run_in_background. Never use nohup, and never end your turn while one of your jobs is running.
- **C on the desktop:** put `C:\msys64\mingw64\bin` first on PATH and check that `gcc -dumpmachine` prints `x86_64-w64-mingw32`. libcft's Windows build line is `make -C host CC=gcc OS=Windows_NT TMP=/tmp TEMP=/tmp <targets>`. Every native fused multiply-add goes through `_mm_fmadd_sd` or `_mm_fmadd_ss`. Reuse DEBRIS-I's `tests\build_i.sh` pattern.
- **C on the box (the lead's runs):** gcc 13.3.0, `x86_64-linux-gnu`; libcft by `make -C cft-fp256/host CC=gcc libcft.a`, and M1 at `build_f.sh`'s O2 flags, as DEBRIS-I did it.
- **Python:** on the desktop, `C:\Users\logan\AppData\Local\Programs\Miniconda3\python.exe -I -B`, with numpy and mpmath; cftc and the interpreter run from the archive's `python\` folder in your scratch. Never run `py_compile` or anything else that writes `__pycache__` in the repository or the ledger.
- **Processes and files:** kill only processes you started, and only by PID. Delete only what you made, and never through a computed path.
- **Earlier studies' records are read-only.** Before your report, check all of these:
  - `sha256sum -c SHA256SUMS` run from `studies\` shows 32 OK;
  - `find studies/debris-a -type f | wc -l` gives 29;
  - `sha256sum -c MANIFEST.sha256` shows 54 OK from `studies\debris-b\`, 136 from `debris-c\`, 73 from `debris-d\`, 60 from `debris-e\`, 61 from `debris-f\`, 43 from `debris-g\`, 149 from `debris-h\`, 119 from `debris-i\`, 38 from `debris-j\`, 37 from `debris-k\`, 38 from `debris-l\`, 151 from `debris-m\` and 89 from `debris-n\`;
  - there is no `__pycache__` anywhere under `studies\`.
- **Host traps:**
  - **System32 before PATH:** from Python, a bare `bash` is the WSL launcher and a bare `timeout` is `TIMEOUT.EXE`. Start every program from Python by its full path, or through the Bash tool.
  - **MSYS `.exe` transparency:** writing a file `X` beside an existing `X.exe` writes to `X.exe`.
  - **CRLF:** any text-mode write from Python on Windows turns every newline into CR+LF. Write bytes, or open with `newline="\n"`, wherever a file's bytes matter. The box's shell will not run a script with CR bytes.
  - **Backslashes:** write any script that contains backslashes with the Write tool, and write Windows paths in commands with forward slashes.
  - **`cd`:** use absolute paths, or `git -C`.
  - **`grep` and CR:** Git Bash's `grep` strips the CR at each line end unless given `-U`. Count CRLF with Python.
  - **Windows paths in `sha256sum`:** pass forward-slashed paths.
  - **Transcripts:** a harness task's `%TEMP%` output file is empty while the agent runs.
  - **Never start a process under `pythonw`,** or detached, on the desktop.
- **No helper agents.**
- **Your final message is your report,** or, for DEBRIS-O's phase 1, its hand-off. Its word limit is in your brief.
- **Before you report,** stop any background work you started. End with what you did not do, and with anything your brief got wrong.

## READY, stated before the first pass

READY applies to DEBRIS-O and to every verifier's verdict. Every load-bearing claim must rest on one of:
- a measurement, with its command and output;
- a fetched source, cited by URL;
- arithmetic from labelled inputs.

Otherwise it is stated as a limit, in terms of the behaviour it concedes. A claim's domain and quantifier are claims, and so is a figure's definition. A number carried over from an earlier study keeps its definition, or it is re-measured.

**From rounds DEBRIS-B to DEBRIS-N:**
- **Every control states its pass and fail criteria before the data, and the code asserts them.** A control that fails as specified is reported as failed, whatever replaces it.
- **Every agreement claim states its tolerance before the data,** with its basis.
- **A measurement with no pass condition states its statistics, its configurations and its sample before the data.** O0, O6, O7 and O-C are such measurements.
- **Every log names the SHA-256 of the script that wrote it,** and the criterion that script asserted. Keep every version of a script that wrote a log, under a name carrying the first 12 hex digits of its hash. Never overwrite a log: number each run's log.
- **Every build prints the SHA-256 of every source it compiles,** and every compile of a cft source prints the source's SHA-256 and the image's.
- **An ESTIMATE names its basis and its range,** and is never added to a MEASURED figure without saying so.
- **A bound over many trials holds only when the trials are independent.** Say what varies from trial to trial.
- **A cause is claimed only when a run isolates it.** Otherwise it is inferred, and labelled so.
- **Every throughput figure names its configuration** (the kind or format, the workers, the lanes, the model, the depth, the priority) and the foreign load of its interval.
- **Every ratio of times says what it divides:** wall times or CPU times, and on which clock.
- **Every comparison names both sides exactly:** the program's format, image SHA-256 and depth; M1's kind and switches; the inputs' hashes; and the stage times.
- **Every mark is counted where it happens,** by format, routine and run.
  - On the desktop, every marked lane is replayed by the interpreter before its state is used.
  - On the box the interpreter cannot run, so a box run carries the executor's state on and logs each mark with its lane, segment and the boundary state before it. DEBRIS-O replays each on the desktop in phase 2. If the replay equals the executor's state, the run stands; if not, that lane's later states are void, and DEBRIS-O redoes its run on the desktop from the replayed state. Past 10 lanes to redo, it asks the lead first.
  - A gate's criterion is evaluated only on states that are unmarked or replayed equal.
- **No figure from O7 is called an error** of the program or of M1. It is a difference between two models.

**New in this round:**
- **A compile has three outcomes:** compiled, with its manifest; refused, by cftc's own name; or not determined at its cap. A compile not determined is never reported as refused.
- **The route is fixed by "The design" §4's rule,** applied to O0's records. It is stated in the hand-off with the records it rests on.
- **Every shadow comparison names its region** (sunlit, penumbra, umbra or annular) and whether its input lies inside §6's band.

A verifier may reuse a run instead of re-running it only when all three of these hold:
- someone other than the author of the work made the run;
- its inputs are identical, file hashes included;
- the verifier re-runs from clean whatever it doubts.

The box's runs are the lead's, from DEBRIS-O's code. So their logs count as made by someone other than DEBRIS-O, but not as independent of DEBRIS-O's code.

Only a wrong answer sends work back: a false claim, a measurement or check that cannot fail, or code that does not build or does not do what its gate says it does. Everything else is a note the lead records, and a sentence that claims too much is narrowed at the merge.
- **Loop cap (Logan, 2026-10-15, carried through the lead's memory):** after three NOT READYs for narrowing reasons, the next pass blocks only on wrong answers.
- **Threat model (Logan, 2026-10-02):** each verifier's brief states one, and findings outside it do not reopen the loop.

## Logan's decisions (each default stands unless changed)

1. **Models:**
   - (a) **Opus for DEBRIS-O, Sonnet for verifier-O,** and Haiku for a merge-check, as in DEBRIS-I;
   - (b) Sonnet for DEBRIS-O and Haiku for verifier-O.
   - Default: (a).
2. **The pin:**
   - (a) **cft-fp256 at `9e8ff270`,** from the ledger's archive, as in DEBRIS-I, J, M and N;
   - (b) their main of 2026-12-01, `be0653be`, which writes the same images for a source that names none of pow, powr, pown, rootn and compound (relayed), and which DEBRIS-P may want for `hip:N`'s fixed tier.
   - Default: (a). DEBRIS-P's plan may move the pin, with a check that O's images are unchanged.
3. **The programs:**
   - (a) **F and S,** as "The design" §4 defines them, each held to O1 to O6, with O7 for each short of the full model;
   - (b) F only;
   - (c) S only.
   - Default: (a). One program saves about a third of the round's desktop and box time (ESTIMATE).
4. **The full model's compile:**
   - (a) **binary64's up to 240 CPU-minutes,** one process started first in phase 1. If it compiles within 2,048 slots, binary128's and binary256's follow, each capped at twice binary64's time (DEBRIS-I's binary256 compiles took 1.31 to 1.40 times its binary64 ones), on the lead's word; the lead asks Logan first if their caps together pass 240 CPU-minutes. A wider format refused or not determined is reported, and F's gates run at the formats that compiled. If binary64's is not determined at its cap, route B proceeds, and the finding goes to cft-fp256's record of it only through Logan;
   - (b) 90 CPU-minutes, as a probe only;
   - (c) up to 8 hours, with the desktop's other work held to 3 processes while it runs.
   - Default: (a).
5. **The box's time:**
   - (a) **O1's box build and O4's full run as short work,** or `shared` at nice 19 when longer; O6 in one `sensitive` window of at most 3 hours, booked by the lead in the day, after the hand-off, and a second of at most 1 hour for any runs it leaves;
   - (b) as (a), with O4 in the `sensitive` window too.
   - Default: (a). Conflicts are never forced; if no window can be had, O6 waits and the lead tells Logan.
6. **Budgets and cuts:**
   - DEBRIS-O's phase 1: 10 hours of wall time, and 360 CPU-minutes on the desktop beside decision 4's compiles, with a message to the lead before passing 240 ("The cost"). Its fixes after a failed box run: 2 hours and 15 CPU-minutes in all. Its phase 2: 3 hours and 30 CPU-minutes;
   - it messages the lead before passing any of these, and before any single desktop run it expects to pass 5 CPU-minutes, except the compiles of O0 and of F's and S's other formats, which are announced as they start, each with its cap;
   - verifier-O: 3 hours and 30 CPU-minutes on the desktop, and up to 30 CPU-minutes on the box, run by the lead at its request;
   - a merge-check: 25 minutes.
   - **If time runs short,** the lead cuts in this order: O5's tides; binary128 in O3 and O4; O4's sample from 64 objects to 16; then one program, S on route A, and on route B the one Logan names.
   - Default: these budgets, and this order of cuts.
7. **Route B's next step** (v1.0's decision 3, unchanged): the lead brings Logan the gap and a drafted request to cft-fp256. Nothing goes to cft-fp256 until he says. Default: as written.
8. **Outputs, per-object data and the push:** the lead commits after verification and the merge; every boundary state, per-object table and the sample's list stay in the ledger's `debris-o\`; the push waits for Logan's word. Default: as written.

## Not in this round

- **Any GPU,** WSL distro or card, and the Arc A750. DEBRIS-P takes the programs to the card.
- **A certificate,** written or audited.
- **Any change to M1's library.** `src\` stays byte for byte as at commit 1646c96. New code goes in `tests\`.
- **Any change to cft-fp256,** or a request to its lead.
- **Another density model,** and DEBRIS-K's decay watch.
- **The service,** CelesTrak, and any download or account.

---

## Brief: DEBRIS-O

You are **DEBRIS-O** in cft-debris, a project for space-debris tracking and simulation. Its folder, `C:\Users\logan\source\repos\cft-debris`, is a public git repository under the MIT licence.

You write M1's full force model as a cft program, or the largest part of it that compiles, as DEBRIS-I did for degree 7 without radiation pressure:
- compiled by cftc from cft-fp256's archive at `9e8ff270`;
- run on libcft's software executor;
- held bit for bit to cftc's reference interpreter, and to M1 set to the same forces.

You first measure what fits (O0), and the route follows from "The design" §4. You also prepare the box's runs, which the lead makes: a day of 64 objects, and the rates. Then, after the lead's runs, you analyse their records and write the build report. You also check DEBRIS-J's and DEBRIS-M's card timings against the slow clock DEBRIS-N found (O-C), from the ledger's records. You never connect to the box, and you touch no GPU. You commit nothing.

**Two phases.**
- **Phase 1:** 10 hours of wall time and 360 CPU-minutes on the desktop, beside decision 4's compiles; message the lead before passing 240. At most 4 processes at once, a long compile included. It ends with your hand-off, your final message, under 900 words:
  - O0's records and the route they give, with the programs you built;
  - the files the lead stages to the box, with their SHA-256, and the run folder's layout;
  - the exact commands in order, each with its expected wall time (ESTIMATE) and what it must print;
  - O-C's result;
  - what is per-object and must come back to the ledger, not the repository.
- **Fixes:** if a box run fails, the lead resumes you with its log. Fix, re-test on the desktop, and hand off again: up to 2 hours and 15 CPU-minutes in all.
- **Phase 2:** 3 hours and 30 CPU-minutes. The lead resumes you when the box's aggregate logs are in `studies\debris-o\box\` and its per-object files are in the ledger's `debris-o\box\`. First replay every mark the box's runs logged, under "READY"'s rule. Then evaluate O4, O6 and O7 from the records, and write the build report. Your final message then is your report.
- **Message the lead** before passing any budget, and before any single desktop run you expect to pass 5 CPU-minutes. The compiles of O0 and of F's and S's other formats are announced as they start instead, each with its cap.

**Start here:**
1. This plan, and `lead.md` from its heading dated 2026-12-07 04:05 to its end.
2. DEBRIS-I: `studies\DEBRIS-I-plan.md`, `studies\DEBRIS-I-build.md` and `studies\DEBRIS-I-report.md`, and its code: `tests\i_gen.py`, `i_vals.py`, `i_run.c`, `m1i.c`, `build_i.sh`, `i_harness.py`, `i_lib.py` and `i_analyze.py`; its records in `studies\debris-i\` and the ledger's `debris-i\`.
3. M1: `src\`, above all `ph_shadow_geom` and `ph_srp` in `src\m1_physics.h`; `studies\DEBRIS-E-build.md` on radiation pressure.
4. cft-fp256, extracted from `cft-debris-ledger\tools\cft-fp256-9e8ff270.tar` into your scratch: `docs\LANGUAGE.md` (the bank's capacity: `bank-capacity` at line 2813, and lines 2883 to 2892; the marked lane, from line 529), `python\cftc\`, the reference interpreter and `host\`.
5. `relayed\2026-12-01-cft-fp256-lead-answers-v1-round-1.md` in the ledger.
6. For O-C: `studies\DEBRIS-N-build.md` (sections 3 and 15), `tests\j_run.c`, `tests\j_harness.py`, `tests\m_screen.c` and `tests\m_gsvc.py`, and the ledger's `debris-j\` and `debris-m\`.

**Where it goes:**
- `tests\`: the new code, `o_*` files. Reuse earlier code by copying it into new files with a note of where it came from; earlier files stay unchanged. A file you reuse unchanged, such as `i_run.c`, is named, not copied. `m1i.c`'s `kern` has no shadow parts, so it is copied as `o_m1i.c`, with a note, and (g) and (h) are added through `m1_vt`'s `shadow_geom` and `srp`.
- `studies\debris-o\`: the logs, the records and the generated sources (data-free), with a `MANIFEST.sha256` over them. The lead puts the box's aggregate logs in `studies\debris-o\box\`.
- `studies\DEBRIS-O-build.md`: the build report.
- `cft-debris-ledger\debris-o\`: every output that names an object or holds its state, and the inputs of O3 (g) and (h), built ones included.
- **In your scratch only:** cft-fp256's sources, libcft's build, every image and bank, and every executable.
- **Paths:** every script takes its paths from its arguments or its run folder, and none hard-codes a home folder.

**O0, the probes** ("The design" §3), first. Start (a) as one process before anything else, with its cap; run (b) and (c) beside it, within the 4 processes. Record every compile in `studies\debris-o\compiles.tsv`: the source's and image's SHA-256, cftc's command, CPU time by cycles, and the manifest's counts (instructions by class, bank by params, consts and routine words, scratch by state, lane params and spills, depth and features), or the refusal by name, or "not determined" at its cap. Apply §4's rule: message the lead with (b)'s and (c)'s records and the programs they give before you build past the generator, and again with (a)'s outcome and the route when it ends. While (a) runs, build S and route B's F.

**The generator,** `tests\o_gen.py`, from `i_gen.py`, with a note: DEBRIS-I's program plus degrees to 20, radiation pressure with the conical shadow as M1 computes it, and the layout argument of "The design" §2. It writes the programs and their part systems, eight a program: I2's six, and (g) the shadow's geometry and (h) radiation pressure. Every data value is a `param` or `lane param` with default 0, π among them, and the sources hold no number but those DEBRIS-I's held.

**The values,** `tests\o_vals.py`, from `i_vals.py`, with a note, adding `cram`, radiation pressure's constants and π, each correctly rounded at the run's format from M1's decimal strings.

**The gates** ("The design" §5 to §7), each with its criteria written into its script before its data, asserted in code, and with a negative control that must fail as specified. The NaN rule holds throughout.
- **O1:** I0's builds and checks; the archive's SHA-256 equals `lead.md`'s; `src\` is byte-identical to commit 1646c96; C1 and C2 as in I0.
- **O2:** I1's runs and criterion for S at four formats and F at three (§11), with C3 and C4. A program deeper than `sw:512` runs 8 lanes, not 16.
- **O3:** I2's parts (a) to (f) with C5 to C11, and (g) and (h) under §6, with C-O1 to C-O3 and C-O6, the assertions outside the band and on the edges and the axis, and the lane's invalid flag. M1's native64 runs with `--cr`.
- **O4:** I3's day under §7, with C-O4, C-O5 and C-O5b and their margins, judged on the box's full run; M1's native64 with `--cr`; 8 objects for 2 hours on the desktop as a functional test, and the full run on the box.
- **O5:** I4 (a) and (b) through O's part systems.
- **O6:** I5's measurement under §10, its configurations fixed in its script, and its durations from a desktop calibration used for nothing else, so that its runs take about 2 hours of a 3-hour window.
- **O7:** §8's measurement, from the box's records of M1, native64 with `--cr`.
- **O-C:** §9's measurement, from the ledger's records, with its method and statistics fixed in its script before the result is computed.

**Phase 2's analysis:** `tests\o_analyze.py`, from `i_analyze.py`, with a note. Its logs hold the aggregates; per-object tables stay in the ledger.

**The build report,** `studies\DEBRIS-O-build.md`, covers: what was built, and how to build and run it; O0's compiles and the route; each program's manifest and layout; each gate's criteria and result; O6's rates, O7's gap and O-C's factors; what DEBRIS-P inherits; and the limits.

**Your report** (phase 2's final message, under 1,200 words): what you built, O0's records and the route, each gate's result, the measurements, what you did not do, and anything this brief got wrong. Label every figure.

## Brief: verifier-O (completed when DEBRIS-O reports)

You are **verifier-O** in cft-debris. Your job is to disconfirm DEBRIS-O's build, its gates, the box's records and O-C, never to fix them. Edit no file outside your scratch. You never connect to the box: any box run you need, the lead runs from your script.

**Threat model.** A wrong answer in DEBRIS-O's work:
- a check that cannot fail;
- a compile reported refused that was not determined, or a route that does not follow from O0's records by "The design" §4;
- a program that differs from its definition, or a model that is not M1's, radiation pressure's four cases above all;
- a part or a trajectory compared at different inputs, times, frames or kinds;
- a tolerance not as stated, or fixed after the data, or an input placed outside §6's band to escape it;
- a rate not as defined, or measured outside its window;
- a clock factor not as defined, or a correction applied where its uncertainty covers it;
- third-party data, an image, a home path or per-object data in the repository.

Findings outside this model are notes and do not reopen the loop.

**Attack these, in this order:**
1. **O0:** re-run two compiles of your own choosing from `compiles.tsv` at `sw:512`, and check their manifests and the route against §4.
2. **O2:** re-run the interpreter against the executor on 4 lanes of your own choosing, at binary64 and binary256, for each program.
3. **O3 (h):** recompute 20 values of radiation pressure with the shadow at binary256, in mpmath at 300 digits with code of your own, across the four regions, the annular one included. Compare with both sides, and check each input's place against §6's band.
4. **O4's configuration:** M1's switches against each program's model, term by term; the stage times; the tolerances in the script against this plan.
5. **The controls bite:** re-run C-O1 to C-O6, C-O5b if it was judged, and two of C3 to C12 of your own choosing.
6. **The sources carry no data,** and no image or bank is in the repository.
7. **O6's records:** the window, the foreign loads, the validity checks and the ratios.
8. **O-C:** recompute one format's J2 factor and one DEBRIS-M piece's from the records.
9. **The repository:** no catalogue number, state, data value, home path or personal string in any file under `studies\` or `tests\`.

**Budget:** 3 hours of wall time and 30 CPU-minutes on the desktop, and up to 30 CPU-minutes on the box. Message the lead before passing either. Your booking is the lead's notice: it already covers your desktop runs.

**Report:** your final message, under 1,200 words. Give each attack's verdict (confirmed, defect, or not determined) with its evidence. For every defect, give the exact passage and what it should say.

## What changed from draft 1 (plan-verifier-O's findings, answered)

plan-verifier-O found no blockers, 9 defects and some notes. Its report is filed verbatim in the ledger, `filed\DEBRIS-O-plan-verifier-O-report.md`; it ran 1,360 words, against its limit of 1,000. Each defect and its answer:
1. **§4 did not decide every case O0 can return.** It now counts a degree as fitting only when it compiled, and F is the highest degree (b) compiled. Each other case is decided: a format refused or not determined, no degree at 2,048, F not above S, no degree 7 at 512, neither program, and a tie between layouts (L1). The depth of 1,024 is predicted, not compiled.
2. **(d) had no cap, and (c)'s cost no basis.** O0's (b) is now an anchor at degree 8, which tells the degree's share from the layout's and the depth's, then a bisection of at most 4 compiles. Every compile but (a) has a cap, and (c)'s cap of 10 CPU-minutes rests on DEBRIS-I's compile times.
3. **F's four formats were not costed.** "The cost" now gives each part's cap. F is not compiled at binary32, and its wider formats are capped at twice its binary64 compile, on DEBRIS-I's ratios; decision 4's caps move from 1.5 to 2 times for the same reason. Phase 1's budget rises from 240 to 360 CPU-minutes, with a message to the lead at 240 (decision 6).
4. **No criterion outside the band.** Outside it, at every format, every output must be finite, and ν exactly 1 in the sunlit region, 0 in the umbra, and within 2^-4 of mpmath's elsewhere. (g)'s criterion now holds for every input, since the shadow's geometry has no inverse trigonometry.
5. **No annular input.** 20 are built in the annular region, at 1.5 to 3 million km.
6. **`--cr` was not stated.** M1's native64 runs with it in O3, O4 and O7. O6 keeps I5's kinds, native64 without it, so that its rates compare with I5's. That departs from the finding's suggestion for O6, and §10 says why.
7. **π was missing from the params.** It is one now, from M1's 100-digit string.
8. **O6's durations.** A desktop calibration fixes them and nothing else, as in DEBRIS-I. At I5's durations the runs take about 2 hours of the window, and a second window of at most 1 hour takes any left (decision 5).
9. **C-O4 and C-O5 had no criteria or margins.** Each fails as specified when one component of one object passes I3's criterion at binary256, and each first asserts that its plant's effect in M1 alone passes 10 times that criterion.

**Its notes, taken:** B0706 and Tuesday's other bookings are in "The machines this week" and the timeline; the inputs of (g) and (h) go to the ledger's `debris-o\`; and O-C states that DEBRIS-M's factor may be not determined.

**Also changed:** the TimeSheet, re-read at 04:54, adds B0703, the box's preflight this morning; a rule for a pause that cft-fp256's lead asks of the desktop; and the lead's slip 16.

**plan-verifier-O's re-check of draft 2** is filed verbatim in the ledger, `filed\DEBRIS-O-plan-verifier-O-recheck-report.md`; it ran 861 words, against its limit of 600. It found no blockers. Its list marks six of its nine defects closed, two closed in part (3 and 4) and one open in part (9); its opening line counts five, three and one. It found two new defects. Draft 3 answers them:
1. **The assertions outside the band cannot reach the clamps,** so draft 2's "These catch a missing clamp" was wrong. Draft 3 corrects it, adds inputs on the penumbra's edges and on the axis with assertions that reach the clamps, states that a missing clamp is then likely to show but not certain, and states why the selects' order cannot be tested.
2. **C-O5's margin had no outcome if not met.** Margins are now judged on the box's 24-hour day; a control whose margin is not met is void, never passed; C-O5b, at degree 7, takes C-O5's place for a program above degree 8; and the desktop test carries no control.

Its other notes are taken: "The cost" now says its caps bound the compiles, and that the message at 240 bounds the rest; the ratio behind F's caps is marked INFERRED at `sw:2048`; and the 1,024 prediction covers route A. Its figure of 1.35 to 1.39 million km for the annular threshold takes the object's distance from the Sun as the Earth's. Behind the Earth it is the Earth's plus the object's own, which gives 1.36 to 1.41 (COMPUTED in the lead's checker), so the plan keeps its figure.

**Draft 4** corrects the lead's slip 17, found in the lead's own reading of draft 3: draft 3 said O4's full run always makes C-O5b's M1 run at degree 7. It does only when S is at degree 7. The full run now adds that run whenever S is not, about 21 minutes on the box at most.

**plan-verifier-O's second re-check, of draft 4,** is filed verbatim in the ledger, `filed\DEBRIS-O-plan-verifier-O-recheck2-report.md`; it ran 818 words, against its limit of 400. It found no blocker, and C-O5b's run, margin and void rule right in every case §3 and §4 allow. It confirmed that a select picks its arm, and that the selects' order cannot matter, in floating point too. It found two defects, which draft 5 answers:
1. **The edge inputs do not reach the clamps of x/A and the root:** rounded to the run's format, an input moves off its edge by many rounding units of x/A. Draft 5 says so, and tests the clamps by the lane's invalid flag instead, on every input, with C-O6, as the re-check suggested. On every sunlit and umbra input the penumbra's arm, computed though not selected, takes all three arguments past their bounds, so a missing clamp of the three is caught on every such input.
2. **"The cost" left out the controls' M1 runs** on the box, C-O4's and C-O5's at cft256 for each program. The box's line now lists every run of O4's full run and sums them: about 112 minutes on route A at 18 runs at once, from G4's and I5's rates, three fifths of it M1's full model at cft256.

Its suggestion to search for states that take x/A past 1 is not needed with the flag.

**plan-verifier-O's third re-check, of draft 5,** is filed verbatim in the ledger, `filed\DEBRIS-O-plan-verifier-O-recheck3-report.md`; it ran 632 words, against its limit of 300. It found no blocker. It judged the flag assertion and C-O6 right, built C-O6 in its scratch and saw it fail as specified, judged the edge sentences right, and recomputed the box's sum at 6,728 s. Its one defect, a claim too broad, is narrowed in draft 6: the arm's arguments pass their bounds on every sunlit and umbra input at least 2^-24 A from an edge, not on every one. Its note on building C-O6 is added there.

## What earlier rounds taught, applied here

- **A compile left running with no record** (DEBRIS-I's I6 wrote nothing in 1,191.7 CPU-s): O0's anchor and bisection measure how the compile's time grows, and every compile's outcome is one of three, recorded.
- **A box route that could not work** (I6's, without mpmath): every compile here is on the desktop, and the box runs images only.
- **A control's plant too small to bite** (DEBRIS-I's C13): each new control's margin is asserted in its script before the data.
- **A kernel whose edges amplify** (DEBRIS-E's 1.2e10 ulps): radiation pressure's criterion has its band, and the inputs outside it are reported.
- **A clock not checked against an outside one** (the lead's slip in DEBRIS-N): O6's rates are timed on the box, a separate Linux host, as I5's were; O-C checks the card's earlier timings.
- **Too many processes on the shared desktop** (DEBRIS-G): the limit of 4 counts a long compile.

## The lead's slips so far

1. **O's plan was not started on 2026-12-03,** though the plan to v1.0 put it after N's merge, made that morning (`lead.md`, 2026-12-03 07:44 and 07:55). The lead's message to Logan put it after the push instead (`lead.md`, 2026-12-03 17:50). Logan then moved O to this Monday. This is slip 15 in `lead.md` (2026-12-03 17:50).
2. **A version of this plan's checker that wrote a log was removed** (slip 16, `lead.md`, 2026-12-07 04:40). A shell heredoc ate a backslash in an edit to `check_plan_o.py`. The broken version, `e75ece4c21cf`, wrote log 003, a SyntaxError, and was then deleted, against the rule that every version that wrote a log is kept. Scripts with backslashes are now written with the Write tool.
3. **Draft 3 said O4's full run always makes C-O5b's M1 run at degree 7** (slip 17, `lead.md`, 2026-12-07 05:28). It does only when S is at degree 7; S may be at degree 8 to 10, or not built. The lead found it reading draft 3 before taking it to Logan; the checker had asserted the sentence's text, not its truth. Draft 4 corrects it.

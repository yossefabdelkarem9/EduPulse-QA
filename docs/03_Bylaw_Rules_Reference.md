# 03 — Bylaw Rules Reference (Assiut FCI, Credit-Hour Bylaw 2011)

> **Purpose.** This file is the single source of truth for every rule the system enforces.
> Every rule has an ID (`R-xx`) that is referenced from code (`config.yaml`, `src/bylaw.py`) and from tests.
> Rules marked *(info)* are documented for completeness but not enforced by the advisor in this version.
> Source documents: `لائحة أسيوط.pdf` (articles cited below) and `كلية.xlsx` (course lists, prerequisites, grade table).

---

## 1. Program structure

| ID | Rule | Source |
|----|------|--------|
| R-01 | Bachelor degree requires passing **144 credit hours** over at least **8 semesters** (4 levels). | Art. 5.2 |
| R-02 | Optional minor = **+15 credit hours** from another department. Major and minor cannot be the same field. | Art. 3, 5.2 |
| R-03 | Student declares the major (and optional minor) after passing **72 credit hours**. | Art. 5.3 |
| R-04 | Four majors: **CS** (Computer Science), **IS** (Information Systems), **IT** (Information Technology), **MM** (Multimedia). | Art. 3 |
| R-05 | Levels by *passed* hours: L1 Freshman `< 36`, L2 Sophomore `36–71`, L3 Junior `72–107`, L4 Senior `≥ 108`. | Art. 5.6 |
| R-06 | Graduation requires **CGPA ≥ 2.0** and all 144 hours. | Art. 14.5, 22 |

### 1.1 Credit distribution (identical for all four majors)

| Category | Mandatory (R) | Elective (E) | Total | xlsx sheet |
|----------|--------------:|-------------:|------:|-----------|
| Humanities / general requirements (HUM) | 10 | 8 | **18** | `انسانية` |
| Basic sciences (MATH, PHYS, EE, CS201/301/302) | 22 | 6 | **28** | `اساسية` (part 1) |
| Basic computing (college core) | 36 | 6 | **42** | `اساسية` (part 2) |
| Specialization (major) | 18 | 24 (= 8 courses) | **42** | `تخصص علوم / نظم / تكنولوجيا / وسائط` |
| Projects & field training | 14 | 0 | **14** | `مشروعات وتدريب` |
| **Total** | | | **144** | |

> Note: a course may be *mandatory* for one major and *elective* for another (e.g. `CS 361 AI` is R for CS, E for IS/IT/MM). The data model stores the requirement type **per (course, major)** pair.

---

## 2. Registration rules

| ID | Rule | Source |
|----|------|--------|
| R-10 | Regular semester load: **min 12, max 18** credit hours. | Art. 8.3 |
| R-11 | *(info)* College council may allow going below min / above max for **graduation** or **medical** reasons — never applied automatically. | Art. 8.3 |
| R-12 | A student may register a course **only if all its prerequisites are passed**. | Art. 8.5 |
| R-13 | Exception (needs department approval): student previously registered the prerequisite and failed it, **or** registers the course and its prerequisite in the same semester. *(info — the advisor never recommends such cases.)* | Art. 8.5 |
| R-14 | *(info)* Withdrawal is allowed only if remaining load stays **≥ 12** hours; grade recorded as `W` (not counted in GPA). | Art. 9.1 |
| R-15 | Student on **academic probation** may register **max 12 hours**; in the graduation semester **+1 course** if it is enough to graduate. Does not apply to summer. | Art. 17 |
| R-16 | Summer semester: 8 weeks. *(Max summer load is not stated in the bylaw → configurable, default 6 hours — **to be confirmed with the college**.)* | Art. 7 |
| R-17 | A course is offered in a specific term (Fall only, Spring only, or both) and is recommended only in that term (`term_offering: strict`). The term is taken from the official student timetables (`data/raw/جدول الطلاب ...xlsx`); courses not found there fall back to the bylaw sheet's term column; 17 electives found in neither are offered in both terms by college decision (`data.offered_both_terms`). Applies to retakes too. | timetables + xlsx |

---

## 3. Grading & GPA

### 3.1 Course grade scale (Art. 14.1)

Course mark out of 100 = 50 coursework (25 periodic + 25 midterm) + 50 final exam (Art. 13).

| Percentage | Letter | Points | Description |
|-----------:|:------:|-------:|-------------|
| 90–100 | A  | 4.0 | Excellent (ممتاز) |
| 85–89  | A- | 3.7 | Excellent |
| 80–84  | B+ | 3.3 | Very good (جيد جدا) |
| 75–79  | B  | 3.0 | Very good |
| 70–74  | B- | 2.7 | Good (جيد) |
| 65–69  | C+ | 2.3 | Good |
| 60–64  | C  | 2.0 | Pass (مقبول) |
| 55–59  | C- | 1.7 | Conditional pass (مقبول مشروط) |
| 50–54  | D+ | 1.3 | Conditional pass |
| 45–49  | D  | 1.0 | Conditional pass |
| < 45   | F  | 0.0 | Fail (راسب) |

| ID | Rule | Source |
|----|------|--------|
| R-20 | Course is **passed** if points **≥ 1.0** (D or better). | Art. 14.1 |
| R-21 | Grades **C-, D+, D** are *conditional pass*: the student must keep CGPA above 2.0, otherwise probation. | Art. 14.1 |
| R-22 | **CGPA = Σ(points × credit hours) / Σ(registered credit hours)**. Non-GPA grades: `W`, `IC` (incomplete), `IP` (in progress), `AU` (audit). | Art. 14.2, 16 |
| R-23 | Overall standing from CGPA: A = 4.0, A- [3.7,4.0), B+ [3.3,3.7), B [3.0,3.3), B- [2.7,3.0), C+ [2.3,2.7), C [2.0,2.3) → **pass**; C- [1.7,2.0), D+ [1.3,1.7), D [1.0,1.3), F [0,1.0) → **fail standing**. | Art. 14.3 |
| R-24 | Honors: CGPA **≥ 3.0**, within **4 academic years**, **no failed course**. | Art. 14.4 |
| R-25 | Attendance < 75% (absence > 25%) → barred from final exam, final = 0. | Art. 11.2, 18 |

---

## 4. Failing, retakes & GPA improvement  *(core of the Academic Advisor)*

| ID | Rule | Source |
|----|------|--------|
| R-30 | A failed course (**F**) **must** be retaken; after passing, the **actual new grade** is used in the CGPA. | Art. 15.1 |
| R-31 | If **CGPA < 2.0**, the student may retake **up to 4 courses** previously passed with a *conditional pass* (C-, D+, D) to improve CGPA; the new grade counts **only if higher**. | Art. 15.2 |
| R-32 | The advisor **may not** ask a student to retake a course passed normally (C or above) just to raise the GPA. | Art. 10 |
| R-33 | The advisor **may** add **up to 6 extra credit hours** beyond graduation requirements, as **new electives not studied before**, to raise CGPA (needs department + college council approval). | Art. 10 |
| R-34 | Probation: CGPA < 2.00 in any semester except the first → probation next semester; must reach 2.0 within **3 consecutive semesters**; warning after 2. | Art. 17 |

> **GPA-replacement policy (configurable).** Art. 15 says the actual grade "is counted" after a successful retake. The system implements **grade replacement** (the old attempt is kept in the transcript but excluded from CGPA), set in `config.yaml` as `retake_policy: replace`. *(To be confirmed with the college — see open questions.)*

---

## 5. Prerequisites

* Stored per course in the level sheets of `كلية.xlsx` (`مستوى اول`, and "مقررات المستوى الثانى/الثالث/الرابع" blocks inside each major sheet).
* A course may have **multiple prerequisites** (continuation rows in the sheet with only a code + name) → **AND** semantics.
* Prerequisites differ slightly per major for the same course (e.g. `CE 221` needs `CS 141` + `CS 201` in CS) → the prerequisite table is keyed by **(major, course)** with a fallback to the general entry.
* Course codes in the sheet are inconsistent (`CS 141`, `CS141`, `CS141  `, ` CE 221`, `IS  411`) → normalized to `^[A-Z]{2,4}\d{3}$` (e.g. `CS141`, `CE221`) during import.

---

## 6. Course coding (Art. 24)

`<DEPT><LEVEL><AREA><SEQ>` — e.g. `CS 361`: department **CS**, level **3**, sub-area **6** (AI area), sequence **1**.
Prefixes: `HUM`, `MATH`, `PHYS`, `EE`, `CS`, `IS`, `IT`, `MM`, `CE`.
The first digit (level) is used as a feature by the data-mining models (course level vs. grade).

---

## 7. Workbook corrections applied by the importer

The importer (`src/import_bylaw.py`) writes every fix to `data/synthetic/import_report.txt`:

* Course codes normalized (`CS 141`, `CS141  `, ` CE 221` → `CS141`, `CE221`); typo `CS652` → `CS352`.
* IS code conflict: the projects sheet lists the IS graduation projects as IS451/IS452, but IS451 is also the "Social Information Systems" elective. The IS level-4 sheet uses IS452/IS453 for the projects, so that coding is used. The IS field training listed as `CS 382` in the IS level-3 sheet is IS352.
* Validation: for all four majors the mandatory credit totals match the bylaw exactly (HUM 10, Basic Sciences 22, Computing Core 36, Specialization 18, Projects 14 = 100 mandatory + 44 elective = 144).

## 8. Level study plan from the timetables

Each timetable sheet belongs to one level (الفرقة الأولى … الرابعة), so the importer also writes
`study_plan.csv` (term, level, course). The advisor ticks these courses first for a student of
that level (after mandatory retakes), and the synthetic students follow them too. Example —
Level 1, Spring: CS141, MATH102, PHYS102, EE102, HUM121, HUM132 + electives HUM112, HUM133
(MATH101 and PHYS101 also run in Spring for students who must retake them).

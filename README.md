# MyAcademic – JNTUK B.Tech R23 SGPA & CGPA Calculator

## Stack
Python Flask, SQLite, HTML5, CSS3, JavaScript, Chart.js and ReportLab.

## Features
- Subject-wise SGPA calculator
- Credit-weighted CGPA across saved semesters
- Target CGPA predictor
- Semester history with delete option
- Semester-wise performance chart
- PDF academic report

## JNTUK B.Tech R23 grade points
| Marks | Grade | Points |
|---|---|---:|
| 90 and above | S | 10 |
| 80–89 | A | 9 |
| 70–79 | B | 8 |
| 60–69 | C | 7 |
| 50–59 | D | 6 |
| 40–49 | E | 5 |
| Below 40 | F | 0 |
| Absent | AB | 0 |

F and AB are included in SGPA with zero grade points. Non-credit audit courses with Satisfactory/Unsatisfactory status are excluded. SGPA and CGPA are rounded to two decimal places. The grade table is configured in `GRADE_POINTS` in `app.py`.

## Formulas
SGPA = Σ(Credit × Grade Point) / Σ(Credits)

CGPA = Σ(Semester SGPA × Semester Credits) / Σ(Semester Credits)

CGPA percentage = (CGPA − 0.5) × 10

Required future SGPA = [Target CGPA × (earned credits + future credits) − current CGPA × earned credits] / future credits

## Setup on Windows
```bash
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Setup on Linux/macOS
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

The SQLite database is created automatically on first run. The `semesters` table stores semester, SGPA, total credits and timestamp. The `subjects` table stores each subject's credits, grade and grade points.

## Architecture
Browser UI → Flask JSON endpoints → validation and weighted calculations → SQLite → dashboard/chart/PDF.

## Notes
This is a student mini-project and personal tracker, not an official marks memo. Enter the final letter grade shown by your college result. Confirm any later official circular or college-specific implementation before relying on the calculation for official academic decisions.

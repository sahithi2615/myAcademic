from flask import Flask, render_template, request, jsonify, send_file, flash, redirect, url_for
import sqlite3, os, io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "myacademic-demo-key")
DB_PATH = os.path.join(os.path.dirname(__file__), "myacademic.db")

# JNTUK-style default grade points. Verify the exact table for your college/regulation.
GRADE_POINTS = {"S": 10, "A": 9, "B": 8, "C": 7, "D": 6, "E": 5, "F": 0, "AB": 0}
GRADE_LABELS = {
    "S": "Superior", "A": "Excellent", "B": "Very Good", "C": "Good",
    "D": "Average", "E": "Pass", "F": "Fail", "AB": "Absent"
}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS semesters(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            semester TEXT NOT NULL,
            sgpa REAL NOT NULL,
            total_credits REAL NOT NULL,
            created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS subjects(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            semester_id INTEGER NOT NULL,
            subject_name TEXT NOT NULL,
            credits REAL NOT NULL,
            grade TEXT NOT NULL,
            grade_point REAL NOT NULL,
            FOREIGN KEY(semester_id) REFERENCES semesters(id) ON DELETE CASCADE
        )""")

def get_history():
    with db() as con:
        return con.execute("SELECT * FROM semesters ORDER BY id DESC").fetchall()

def weighted_cgpa(rows):
    total_credits = sum(float(r["total_credits"]) for r in rows)
    if total_credits <= 0:
        return 0.0
    return round(sum(float(r["sgpa"]) * float(r["total_credits"]) for r in rows) / total_credits, 2)

@app.route("/")
def index():
    history = get_history()
    cgpa = weighted_cgpa(history)
    total_credits = round(sum(float(r["total_credits"]) for r in history), 2)
    chart_labels = [r["semester"] for r in reversed(history)]
    chart_values = [float(r["sgpa"]) for r in reversed(history)]
    return render_template("index.html", history=history, cgpa=cgpa,
                           total_credits=total_credits, chart_labels=chart_labels,
                           chart_values=chart_values, grade_points=GRADE_POINTS)

@app.post("/api/calculate")
def calculate():
    data = request.get_json(silent=True) or {}
    semester = str(data.get("semester", "")).strip()
    subjects = data.get("subjects", [])
    if not semester or not subjects:
        return jsonify(ok=False, error="Enter a semester and at least one subject."), 400
    total_credits = 0.0
    weighted_points = 0.0
    clean_subjects = []
    try:
        for s in subjects:
            name = str(s.get("name", "")).strip()
            credits = float(s.get("credits", 0))
            grade = str(s.get("grade", "")).upper().strip()
            if not name or credits <= 0 or grade not in GRADE_POINTS:
                raise ValueError("Each subject needs a name, positive credits and a valid grade.")
            gp = GRADE_POINTS[grade]
            total_credits += credits
            weighted_points += credits * gp
            clean_subjects.append((name, credits, grade, gp))
    except (ValueError, TypeError):
        return jsonify(ok=False, error="Check subject names, credits and grades. Credits must be greater than zero."), 400
    sgpa = round(weighted_points / total_credits, 2)
    with db() as con:
        cur = con.execute("INSERT INTO semesters(semester,sgpa,total_credits,created_at) VALUES(?,?,?,?)",
                          (semester, sgpa, total_credits, datetime.now().strftime("%Y-%m-%d %H:%M")))
        sid = cur.lastrowid
        con.executemany("INSERT INTO subjects(semester_id,subject_name,credits,grade,grade_point) VALUES(?,?,?,?,?)",
                        [(sid, *s) for s in clean_subjects])
    history = get_history()
    return jsonify(ok=True, sgpa=sgpa, total_credits=round(total_credits,2),
                   cgpa=weighted_cgpa(history), message="Semester result saved successfully!")

@app.get("/api/history/<int:semester_id>")
def semester_details(semester_id):
    with db() as con:
        sem = con.execute("SELECT * FROM semesters WHERE id=?", (semester_id,)).fetchone()
        subjects = con.execute("SELECT * FROM subjects WHERE semester_id=?", (semester_id,)).fetchall()
    if not sem:
        return jsonify(ok=False, error="Semester not found."), 404
    return jsonify(ok=True, semester=dict(sem), subjects=[dict(s) for s in subjects])

@app.post("/api/delete/<int:semester_id>")
def delete_semester(semester_id):
    with db() as con:
        con.execute("DELETE FROM subjects WHERE semester_id=?", (semester_id,))
        con.execute("DELETE FROM semesters WHERE id=?", (semester_id,))
    return jsonify(ok=True)

@app.post("/api/predict")
def predict():
    data = request.get_json(silent=True) or {}
    target = float(data.get("target", 0))
    future_credits = float(data.get("future_credits", 0))
    history = get_history()
    earned_credits = sum(float(r["total_credits"]) for r in history)
    current_cgpa = weighted_cgpa(history)
    if target < 0 or target > 10 or future_credits <= 0:
        return jsonify(ok=False, error="Target must be between 0 and 10, and future credits must be positive."), 400
    if earned_credits == 0:
        return jsonify(ok=False, error="Save at least one semester before predicting."), 400
    required = (target * (earned_credits + future_credits) - current_cgpa * earned_credits) / future_credits
    if required > 10:
        message = "This target is not mathematically possible with the entered future credits."
    elif required <= 0:
        message = "You have already secured enough points for this target."
    else:
        message = f"You need an average SGPA of {required:.2f} in the remaining credits."
    return jsonify(ok=True, current_cgpa=current_cgpa, required_sgpa=round(required,2), message=message,
                   possible=(required <= 10))

@app.get("/report.pdf")
def report_pdf():
    history = get_history()
    cgpa = weighted_cgpa(history)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=18*mm, bottomMargin=18*mm)
    styles = getSampleStyleSheet()
    story = [Paragraph("MyAcademic – Academic Performance Report", styles["Title"]),
             Spacer(1, 6*mm),
             Paragraph(f"Generated on: {datetime.now().strftime('%d-%m-%Y %H:%M')}", styles["Normal"]),
             Spacer(1, 5*mm),
             Paragraph(f"<b>Overall CGPA:</b> {cgpa:.2f} / 10", styles["Heading2"]),
             Paragraph(f"<b>Total completed credits:</b> {sum(float(r['total_credits']) for r in history):.2f}", styles["Normal"]),
             Spacer(1, 5*mm)]
    data = [["Semester", "SGPA", "Credits", "Saved on"]]
    for r in reversed(history):
        data.append([r["semester"], f"{float(r['sgpa']):.2f}", f"{float(r['total_credits']):.2f}", r["created_at"]])
    if len(data) == 1:
        data.append(["No semester records yet", "-", "-", "-"])
    table = Table(data, repeatRows=1, colWidths=[45*mm, 25*mm, 25*mm, 55*mm])
    table.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#6655d9")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("GRID",(0,0),(-1,-1),0.5,colors.HexColor("#dddddd")),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f3f1ff")]),
        ("PADDING",(0,0),(-1,-1),8)
    ]))
    story.append(table)
    story += [Spacer(1, 8*mm), Paragraph("Calculation method: credit-weighted average. SGPA = Σ(Credit × Grade Point) / Σ(Credits). CGPA = Σ(SGPA × Semester Credits) / Σ(Semester Credits).", styles["BodyText"]),
              Spacer(1, 3*mm), Paragraph("Note: This report is for personal academic tracking. Confirm official results with your college/university.", styles["Italic"])]
    doc.build(story)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="MyAcademic_Report.pdf", mimetype="application/pdf")

@app.route("/about")
def about():
    return render_template("about.html", grade_points=GRADE_POINTS, grade_labels=GRADE_LABELS)

init_db()
if __name__ == "__main__":
    app.run(debug=True)
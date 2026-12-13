from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "student-management-secret"
DB = Path(__file__).with_name("students.db")

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_number TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            department TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            grade REAL NOT NULL CHECK(grade >= 0 AND grade <= 20),
            UNIQUE(student_id, course_id),
            FOREIGN KEY(student_id) REFERENCES students(id),
            FOREIGN KEY(course_id) REFERENCES courses(id)
        );
        """)

@app.route("/")
def index():
    with get_db() as db:
        students = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        courses = db.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
        grades = db.execute("SELECT COUNT(*) FROM grades").fetchone()[0]
    return render_template("index.html", students=students, courses=courses, grades=grades)

@app.route("/students", methods=["GET", "POST"])
def students_page():
    with get_db() as db:
        if request.method == "POST":
            try:
                db.execute(
                    "INSERT INTO students(student_number,name,email,department) VALUES(?,?,?,?)",
                    (request.form["student_number"], request.form["name"],
                     request.form["email"], request.form["department"])
                )
                db.commit()
                flash("Student added successfully.")
            except sqlite3.IntegrityError:
                flash("Student number already exists.")
            return redirect(url_for("students_page"))
        q = request.args.get("q", "")
        students = db.execute(
            "SELECT * FROM students WHERE name LIKE ? OR student_number LIKE ? ORDER BY id DESC",
            (f"%{q}%", f"%{q}%")
        ).fetchall()
    return render_template("students.html", students=students, q=q)


@app.route("/students/view/<int:id>")
def view_student(id):
    with get_db() as db:
        student = db.execute(
            "SELECT * FROM students WHERE id=?", (id,)
        ).fetchone()

        if student is None:
            return "Student not found", 404

        grades = db.execute("""
            SELECT courses.name AS course, courses.code, grades.grade
            FROM grades
            JOIN courses ON courses.id = grades.course_id
            WHERE grades.student_id = ?
        """, (id,)).fetchall()

    return render_template(
        "student_details.html",
        student=student,
        grades=grades
    )

@app.route("/students/edit/<int:id>", methods=["GET", "POST"])
def edit_student(id):
    with get_db() as db:
        student = db.execute(
            "SELECT * FROM students WHERE id=?", (id,)
        ).fetchone()

        if student is None:
            return "Student not found", 404

        if request.method == "POST":
            try:
                db.execute("""
                    UPDATE students
                    SET student_number=?, name=?, email=?, department=?
                    WHERE id=?
                """, (
                    request.form["student_number"],
                    request.form["name"],
                    request.form["email"],
                    request.form["department"],
                    id
                ))
                db.commit()
                flash("Student updated successfully.")
                return redirect(url_for("students_page"))
            except sqlite3.IntegrityError:
                flash("Student number already exists.")

        student = db.execute(
            "SELECT * FROM students WHERE id=?", (id,)
        ).fetchone()

    return render_template("edit_student.html", student=student)

@app.route("/students/delete/<int:id>", methods=["POST"])
def delete_student(id):
    with get_db() as db:
        db.execute("DELETE FROM grades WHERE student_id=?", (id,))
        db.execute("DELETE FROM students WHERE id=?", (id,))
        db.commit()
    flash("Student deleted.")
    return redirect(url_for("students_page"))

@app.route("/courses", methods=["GET", "POST"])
def courses_page():
    with get_db() as db:
        if request.method == "POST":
            try:
                db.execute("INSERT INTO courses(name,code) VALUES(?,?)",
                           (request.form["name"], request.form["code"]))
                db.commit()
                flash("Course added successfully.")
            except sqlite3.IntegrityError:
                flash("Course code already exists.")
            return redirect(url_for("courses_page"))
        courses = db.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()
    return render_template("courses.html", courses=courses)

@app.route("/courses/delete/<int:id>", methods=["POST"])
def delete_course(id):
    with get_db() as db:
        db.execute("DELETE FROM grades WHERE course_id=?", (id,))
        db.execute("DELETE FROM courses WHERE id=?", (id,))
        db.commit()
    flash("Course deleted.")
    return redirect(url_for("courses_page"))

@app.route("/grades", methods=["GET", "POST"])
def grades_page():
    with get_db() as db:
        if request.method == "POST":
            try:
                grade = float(request.form["grade"])
                if not 0 <= grade <= 20:
                    raise ValueError()
                db.execute("INSERT INTO grades(student_id,course_id,grade) VALUES(?,?,?)",
                           (request.form["student_id"], request.form["course_id"], grade))
                db.commit()
                flash("Grade recorded successfully.")
            except (ValueError, sqlite3.IntegrityError):
                flash("Invalid grade or a grade already exists for this course.")
            return redirect(url_for("grades_page"))
        students = db.execute("SELECT * FROM students ORDER BY name").fetchall()
        courses = db.execute("SELECT * FROM courses ORDER BY name").fetchall()
        grades = db.execute("""
            SELECT grades.id, students.name AS student, courses.name AS course, grades.grade
            FROM grades JOIN students ON students.id=grades.student_id
            JOIN courses ON courses.id=grades.course_id ORDER BY grades.id DESC
        """).fetchall()
    return render_template("grades.html", students=students, courses=courses, grades=grades)

@app.route("/grades/delete/<int:id>", methods=["POST"])
def delete_grade(id):
    with get_db() as db:
        db.execute("DELETE FROM grades WHERE id=?", (id,))
        db.commit()
    return redirect(url_for("grades_page"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)

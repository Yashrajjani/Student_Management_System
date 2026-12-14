
from flask import Flask, render_template, request, redirect, url_for
import sqlite3

app = Flask(__name__)

# Database connection
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn



# Create database tables
def create_table():
    conn = get_db_connection()

    # Student table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            course TEXT NOT NULL,
            semester INTEGER NOT NULL,
            email TEXT
        )
    """)

    # Attendance table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            attendance_date TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Present', 'Absent')),
            UNIQUE(student_id, attendance_date),
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    """)

    # Subjects table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            subject_id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_name TEXT NOT NULL,
            semester INTEGER NOT NULL
        )
    """)

    # Marks table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS marks (
            marks_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            marks_obtained REAL NOT NULL,
            maximum_marks REAL NOT NULL,
            UNIQUE(student_id, subject_id),
            FOREIGN KEY(student_id) REFERENCES students(student_id),
            FOREIGN KEY(subject_id) REFERENCES subjects(subject_id),
            CHECK(marks_obtained >= 0),
            CHECK(maximum_marks > 0),
            CHECK(marks_obtained <= maximum_marks)
        )
    """)

    conn.commit()
    conn.close()



# Home page - display students


@app.route("/")
def index():

    search = request.args.get("search", "").strip()

    conn = get_db_connection()

    # Student Search
    if search:
        students = conn.execute(
            """SELECT * FROM students
               WHERE name LIKE ?
               OR CAST(student_id AS TEXT) LIKE ?
               ORDER BY student_id DESC""",
            (f"%{search}%", f"%{search}%")
        ).fetchall()

    else:
        students = conn.execute(
            "SELECT * FROM students ORDER BY student_id DESC"
        ).fetchall()

    # Total Students
    total_students = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]



    # Total Subjects
    total_subjects = conn.execute(
        "SELECT COUNT(*) FROM subjects"
    ).fetchone()[0]
        # Recent Students
    recent_students = conn.execute("""
        SELECT * FROM students
        ORDER BY student_id DESC
        LIMIT 5
    """).fetchall()


    # Average Attendance Percentage
    attendance_data = conn.execute("""
        SELECT
            COUNT(*) AS total_days,
            SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_days
        FROM attendance
    """).fetchone()

    if attendance_data["total_days"] > 0:
        average_attendance = round(
            (attendance_data["present_days"] or 0)
            / attendance_data["total_days"] * 100, 2
        )
    else:
        average_attendance = 0

    # Average Marks Percentage
    marks_data = conn.execute("""
        SELECT
            SUM(marks_obtained) AS obtained,
            SUM(maximum_marks) AS maximum
        FROM marks
    """).fetchone()

    if marks_data["maximum"] and marks_data["maximum"] > 0:
        average_marks = round(
            marks_data["obtained"] / marks_data["maximum"] * 100, 2
        )
    else:
        average_marks = 0

    conn.close()

    return render_template(
        "index.html",
        students=students,
        search=search,
        total_students=total_students,
        total_subjects=total_subjects,
        average_attendance=average_attendance,
        average_marks=average_marks,
        recent_students=recent_students
    )



@app.route("/student/<int:student_id>")
def student_details(student_id):

    conn = get_db_connection()

    student = conn.execute(
        "SELECT * FROM students WHERE student_id = ?",
        (student_id,)
    ).fetchone()

    if student is None:
        conn.close()
        return "Student not found", 404

    # Attendance Summary
    attendance = conn.execute("""
        SELECT
            COUNT(*) AS total_days,
            SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_days
        FROM attendance
        WHERE student_id = ?
    """, (student_id,)).fetchone()

    total_days = attendance["total_days"] or 0
    present_days = attendance["present_days"] or 0

    attendance_percentage = (
        round(present_days / total_days * 100, 2)
        if total_days > 0 else 0
    )

    # Marks Summary
    marks = conn.execute("""
        SELECT
            SUM(marks_obtained) AS obtained,
            SUM(maximum_marks) AS maximum
        FROM marks
        WHERE student_id = ?
    """, (student_id,)).fetchone()

    obtained = marks["obtained"] or 0
    maximum = marks["maximum"] or 0

    marks_percentage = (
        round(obtained / maximum * 100, 2)
        if maximum > 0 else 0
    )

    conn.close()

    return render_template(
        "student_details.html",
        student=student,
        total_days=total_days,
        present_days=present_days,
        attendance_percentage=attendance_percentage,
        marks_percentage=marks_percentage
    )



# Your existing Edit Student route comes below
# Add student
@app.route("/add", methods=["POST"])
def add_student():
    name = request.form["name"].strip()
    course = request.form["course"].strip()
    semester = request.form["semester"]
    email = request.form["email"].strip()

    if not name or not course or not semester:
        return "Please fill all required fields.", 400

    try:
        semester = int(semester)

        if semester < 1 or semester > 8:
            return "Invalid semester.", 400

        conn = get_db_connection()

        conn.execute(
            """INSERT INTO students (name, course, semester, email)
               VALUES (?, ?, ?, ?)""",
            (name, course, semester, email)
        )

        conn.commit()
        conn.close()

        return redirect(url_for("index"))

    except ValueError:
        return "Semester must be a number.", 400


# Edit student - display existing details
@app.route("/edit/<int:student_id>", methods=["GET", "POST"])
def edit_student(student_id):

    conn = get_db_connection()

    student = conn.execute(
        "SELECT * FROM students WHERE student_id = ?",
        (student_id,)
    ).fetchone()

    if student is None:
        conn.close()
        return "Student not found", 404

    # Update student details
    if request.method == "POST":

        name = request.form["name"].strip()
        course = request.form["course"].strip()
        semester = request.form["semester"]
        email = request.form["email"].strip()

        try:
            semester = int(semester)

            if not name or not course or semester < 1 or semester > 8:
                conn.close()
                return "Please enter valid student details.", 400

            conn.execute(
                """UPDATE students
                   SET name = ?, course = ?, semester = ?, email = ?
                   WHERE student_id = ?""",
                (name, course, semester, email, student_id)
            )

            conn.commit()
            conn.close()

            return redirect(url_for("index"))

        except ValueError:
            conn.close()
            return "Semester must be a number.", 400

    conn.close()

    return render_template("edit.html", student=student)



# Delete student
@app.route("/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    conn = get_db_connection()

    conn.execute(
        "DELETE FROM students WHERE student_id = ?",
        (student_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("index"))


# Attendance Management
@app.route("/attendance", methods=["GET", "POST"])
def attendance():

    conn = get_db_connection()

    if request.method == "POST":

        student_id = request.form["student_id"]
        attendance_date = request.form["attendance_date"]
        status = request.form["status"]

        if status not in ["Present", "Absent"]:
            conn.close()
            return "Invalid attendance status.", 400

        try:
            conn.execute("""
                INSERT INTO attendance
                (student_id, attendance_date, status)
                VALUES (?, ?, ?)
                ON CONFLICT(student_id, attendance_date)
                DO UPDATE SET status = excluded.status
            """, (student_id, attendance_date, status))

            conn.commit()
            conn.close()

            return redirect(url_for("attendance"))

        except sqlite3.Error as e:
            conn.close()
            return f"Database error: {e}", 500

    students = conn.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    records = conn.execute("""
        SELECT attendance.*, students.name
        FROM attendance
        JOIN students
        ON attendance.student_id = students.student_id
        ORDER BY attendance_date DESC, attendance_id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "attendance.html",
        students=students,
        records=records
    )
@app.route("/attendance_report")
def attendance_report():

    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            students.student_id,
            students.name,
            COUNT(attendance.attendance_id) AS total_days,
            SUM(CASE WHEN attendance.status = 'Present' THEN 1 ELSE 0 END) AS present_days,
            SUM(CASE WHEN attendance.status = 'Absent' THEN 1 ELSE 0 END) AS absent_days
        FROM students
        LEFT JOIN attendance
        ON students.student_id = attendance.student_id
        GROUP BY students.student_id
    """)

    records = cursor.fetchall()
    conn.close()

    return render_template("attendance_report.html", records=records)

@app.route("/subjects", methods=["GET", "POST"])
def subjects():

    conn = get_db_connection()

    if request.method == "POST":
        subject_name = request.form["subject_name"]
        semester = request.form["semester"]

        conn.execute("""
            INSERT INTO subjects (subject_name, semester)
            VALUES (?, ?)
        """, (subject_name, semester))

        conn.commit()

    subjects = conn.execute("""
        SELECT * FROM subjects
        ORDER BY semester, subject_name
    """).fetchall()

    conn.close()

    return render_template("subjects.html", subjects=subjects)

@app.route("/add_marks", methods=["GET", "POST"])
def add_marks():

    conn = get_db_connection()

    if request.method == "POST":
        student_id = request.form["student_id"]
        subject_id = request.form["subject_id"]
        marks_obtained = float(request.form["marks_obtained"])
        maximum_marks = float(request.form["maximum_marks"])

        if maximum_marks <= 0 or marks_obtained < 0 or marks_obtained > maximum_marks:
            conn.close()
            return "Invalid marks! Please check the maximum and obtained marks."

        conn.execute("""
            INSERT INTO marks
            (student_id, subject_id, marks_obtained, maximum_marks)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(student_id, subject_id)
            DO UPDATE SET
                marks_obtained = excluded.marks_obtained,
                maximum_marks = excluded.maximum_marks
        """, (student_id, subject_id, marks_obtained, maximum_marks))

        conn.commit()

    students = conn.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    subjects = conn.execute(
        "SELECT * FROM subjects ORDER BY subject_name"
    ).fetchall()

    conn.close()

    return render_template(
        "add_marks.html",
        students=students,
        subjects=subjects
    )

@app.route("/marks_report")
def marks_report():

    conn = get_db_connection()

    records = conn.execute("""
        SELECT
            students.student_id,
            students.name,
            subjects.subject_name,
            marks.marks_obtained,
            marks.maximum_marks,
            ROUND(
                (marks.marks_obtained * 100.0) / marks.maximum_marks,
                2
            ) AS percentage
        FROM marks
        JOIN students
            ON marks.student_id = students.student_id
        JOIN subjects
            ON marks.subject_id = subjects.subject_id
        ORDER BY students.name, subjects.subject_name
    """).fetchall()

    conn.close()

    return render_template("marks_report.html", records=records)

if __name__ == "__main__":
    create_table()
    app.run(debug=True)

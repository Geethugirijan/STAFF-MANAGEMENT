from datetime import datetime
from flask import Flask, render_template, request, redirect, session, flash,get_flashed_messages
import mysql.connector

app = Flask(__name__)
app.secret_key = "mysecret"  # for session management

# ---------------- DB CONNECTION ----------------
def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="geethu",
        password="40820#Gs",
        database="staffmanagement"
    )

# ---------------- LOGIN / LOGOUT ----------------
@app.route('/')
def login():
    return render_template("login.html")

@app.route('/login_post', methods=['POST'])
def login_post():
    username = request.form.get('username')
    password = request.form.get('password')

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM login WHERE username=%s AND password=%s", (username, password))
    user = cursor.fetchone()
    conn.close()

    if user:
        session['userid'] = user['login_id']
        session['staffid'] = user.get('staffid')
        session['username'] = user['username']
        session['usertype'] = user['usertype']

        if user['usertype'] == 'admin':
            return redirect('/admin_home')
        else:
            return redirect('/staff_home')
    else:
        flash("Invalid username or password!", "error")
        return redirect('/')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ---------------- HOME PAGES ----------------
@app.route('/admin_home')
def admin_home():
    if session.get('usertype') != 'admin':
        return redirect('/')
    return render_template("admin_home.html", username=session.get('username'))

@app.route('/staff_home')
def staff_home():
    if session.get('usertype') != 'staff':
        return redirect('/')
    return render_template("staff_home.html", username=session.get('username'))

# ---------------- ADMIN: REGISTER STAFF ----------------
@app.route('/register_staff', methods=['GET','POST'])
def register_staff():
    # Only admins can access
    if session.get('usertype') != 'admin':
        return redirect('/')

    if request.method == 'POST':
        staffname = request.form.get('staffname', '').strip()
        gender = request.form.get('gender')
        dob = request.form.get('dob')
        city = request.form.get('city', '').strip()
        state = request.form.get('state', '').strip()
        place = request.form.get('place', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        jobtype = request.form.get('jobtype', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        errors = []

        # Server-side validation
        if not staffname: errors.append("Staff name is required.")
        if gender not in ['Male', 'Female', 'Other']: errors.append("Please select a valid gender.")
        if not dob: errors.append("Date of Birth is required.")
        if not city: errors.append("City is required.")
        if not state: errors.append("State is required.")
        if not place: errors.append("Place is required.")
        if not email or '@' not in email: errors.append("Valid email is required.")
        if not phone or not phone.isdigit() or len(phone) < 10: errors.append("Valid 10-digit phone number is required.")
        if not jobtype: errors.append("Job type is required.")
        if not username: errors.append("Username is required.")
        if not password or len(password) < 4: errors.append("Password must be at least 4 characters.")

        # Check if username exists
        if username:
            conn = get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM login WHERE username=%s", (username,))
            if cursor.fetchone():
                errors.append("Username already exists.")
            cursor.close()
            conn.close()

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register_staff.html")

        # Insert into DB
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO staff (staffname, gender, dob, city, state, place, email, phone, jobtype)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (staffname, gender, dob, city, state, place, email, phone, jobtype))
        staffid = cursor.lastrowid

        cursor.execute("""
            INSERT INTO login (staffid, username, password, usertype)
            VALUES (%s,%s,%s,'staff')
        """, (staffid, username, password))
        conn.commit()
        cursor.close()
        conn.close()

        flash("✅ Staff registered successfully!", "success")
        return redirect('/register_staff')

    # GET request – just render the template, no need to call get_flashed_messages() here
    return render_template("register_staff.html")


# ---------------- STAFF: UPDATE PROFILE ----------------
@app.route('/update_profile', methods=['GET', 'POST'])
def update_profile():
    if session.get('usertype') != 'staff':
        return redirect('/')

    staffid = session.get('staffid')
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        staffname = request.form['staffname']
        gender = request.form['gender']
        dob = request.form['dob']
        city = request.form['city']
        state = request.form['state']
        place = request.form['place']
        jobtype = request.form['jobtype']
        email = request.form['email']
        phone = request.form['phone']
        username = request.form['username']
        password = request.form['password'].strip()

        # Update staff info
        cursor.execute("""
            UPDATE staff
            SET staffname=%s, gender=%s, dob=%s, city=%s, state=%s, place=%s,
                jobtype=%s, email=%s, phone=%s
            WHERE staffid=%s
        """, (staffname, gender, dob, city, state, place, jobtype, email, phone, staffid))

        # Fetch the corresponding login ID
        cursor.execute("SELECT login_id FROM login WHERE staffid=%s", (staffid,))
        login = cursor.fetchone()
        login_id = login['login_id']

        # Update login credentials
        if password:
            cursor.execute("""
                UPDATE login SET username=%s, password=%s WHERE login_id=%s
            """, (username, password, login_id))
        else:
            cursor.execute("""
                UPDATE login SET username=%s WHERE login_id=%s
            """, (username, login_id))

        conn.commit()
        conn.close()

        flash("✅ Profile updated successfully!", "success")
        return redirect('/staff_home')

    # ✅ GET request — fetch staff details to prefill form
    cursor.execute("""
        SELECT s.*, l.username
        FROM staff s
        JOIN login l ON s.staffid = l.staffid
        WHERE s.staffid = %s
    """, (staffid,))
    user = cursor.fetchone()
    conn.close()

    return render_template('update_profile.html', user=user)

# ---------------- STAFF: MARK ATTENDANCE ----------------
@app.route('/mark_attendance', methods=['GET','POST'])
def mark_attendance():
    if session.get('usertype') != 'staff':
        return redirect('/')
    
    staffid = session.get('staffid')
    today = datetime.now().date()

    if request.method == 'POST':
        action = request.form.get('action')
        conn = get_connection()
        cursor = conn.cursor()

        if action == 'checkin':
            # Insert a new check-in record
            cursor.execute("""
                INSERT INTO attendance (staffid, date, checkin_time, status)
                VALUES (%s, %s, %s, 'Present')
            """, (staffid, today, datetime.now().strftime("%H:%M:%S")))
            conn.commit()
            flash("✅ Checked in successfully!", "success")

        elif action == 'checkout':
            # Find the most recent check-in today without checkout_time
            cursor.execute("""
                SELECT checkin_id FROM attendance
                WHERE staffid=%s AND date=%s AND checkout_time IS NULL
                ORDER BY checkin_id DESC
                LIMIT 1
            """, (staffid, today))
            record = cursor.fetchone()
            if record:
                cursor.execute("""
                    UPDATE attendance
                    SET checkout_time=%s
                    WHERE checkin_id=%s
                """, (datetime.now().strftime("%H:%M:%S"), record[0]))
                conn.commit()
                flash("✅ Checked out successfully!", "success")
            else:
                flash("❌ No check-in found to check out!", "error")

        conn.close()
        return redirect('/mark_attendance')

    return render_template("attendance.html")


# ---------------- STAFF: VIEW ATTENDANCE + SALARY ----------------
@app.route('/staff_report')
def staff_report():
    if session.get('usertype') != 'staff':
        return redirect('/')

    staffid = session.get('staffid')
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Attendance records
    cursor.execute("SELECT date, checkin_time, checkout_time, status FROM attendance WHERE staffid=%s ORDER BY date DESC", (staffid,))
    attendance_records = cursor.fetchall()

    # Total attendance hours
    cursor.execute("SELECT IFNULL(SUM(TIMESTAMPDIFF(HOUR, checkin_time, checkout_time)),0) AS attendance_hours FROM attendance WHERE staffid=%s", (staffid,))
    attendance_hours = cursor.fetchone()['attendance_hours']

    # Overtime hours
    cursor.execute("SELECT IFNULL(SUM(hours),0) AS overtime_hours FROM overtime WHERE staff_id=%s AND status='Approved'", (staffid,))
    overtime_hours = cursor.fetchone()['overtime_hours']

    rate_per_hour = 200
    overtime_rate = 100
    total_hours = attendance_hours + overtime_hours
    total_salary = (attendance_hours * rate_per_hour) + (overtime_hours * overtime_rate)

    conn.close()
    return render_template("staff_report.html",
                           attendance_records=attendance_records,
                           attendance_hours=attendance_hours,
                           overtime_hours=overtime_hours,
                           total_hours=total_hours,
                           total_salary=total_salary)

# ---------------- STAFF: REQUEST OVERTIME ----------------
@app.route('/request_overtime', methods=['GET','POST'])
def request_overtime():
    if session.get('usertype') != 'staff':
        return redirect('/')
    staffid = session.get('staffid')

    if request.method == 'POST':
        date = request.form['date']
        hours = request.form['hours']

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO overtime (staff_id, date, hours, status) VALUES (%s,%s,%s,'Pending')",
                       (staffid, date, hours))
        conn.commit()
        conn.close()
        return redirect('/request_overtime')

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM overtime WHERE staff_id=%s ORDER BY date DESC", (staffid,))
    records = cursor.fetchall()
    conn.close()

    return render_template("request_overtime.html", records=records)

# ---------------- ADMIN: VIEW ATTENDANCE ----------------
@app.route('/view_attendance')
def view_attendance():
    if session.get('usertype') != 'admin':
        return redirect('/')
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT a.checkin_id, a.staffid, s.staffname, a.date, a.checkin_time, a.checkout_time, a.status
        FROM attendance a
        JOIN staff s ON a.staffid = s.staffid
        ORDER BY a.date DESC
    """)
    records = cursor.fetchall()
    conn.close()
    return render_template("view_attendance.html", records=records)

# ---------------- ADMIN: VIEW / APPROVE OVERTIME ----------------
@app.route('/admin_view_overtime')
def admin_view_overtime():
    if session.get('usertype') != 'admin':
        return redirect('/')
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT o.overtime_id, o.staff_id, s.staffname, o.date, o.hours, o.status
        FROM overtime o
        JOIN staff s ON o.staff_id = s.staffid
        ORDER BY o.date DESC
    """)
    records = cursor.fetchall()
    conn.close()
    return render_template("admin_overtime.html", records=records)

@app.route('/approve_overtime/<int:overtime_id>')
def approve_overtime(overtime_id):
    if session.get('usertype') != 'admin':
        return redirect('/')
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE overtime SET status='Approved' WHERE overtime_id=%s", (overtime_id,))
    conn.commit()
    conn.close()
    flash("✅ Overtime approved!", "success")
    return redirect('/admin_view_overtime')

@app.route('/reject_overtime/<int:overtime_id>')
def reject_overtime(overtime_id):
    if session.get('usertype') != 'admin':
        return redirect('/')
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE overtime SET status='Rejected' WHERE overtime_id=%s", (overtime_id,))
    conn.commit()
    conn.close()
    flash("❌ Overtime rejected!", "error")
    return redirect('/admin_view_overtime')

# ---------------- ADMIN: SALARY REPORT ----------------
@app.route('/salary_report')
def salary_report():
    if session.get('usertype') != 'admin':
        return redirect('/')
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT s.staffid, s.staffname,
               IFNULL(a.days_present, 0) AS days_present,
               IFNULL(a.total_hours, 0) AS total_hours,
               IFNULL(a.total_hours, 0) * 200 + IFNULL(o.total_overtime, 0) * 100 AS salary_amount
        FROM staff s
        LEFT JOIN (
            SELECT staffid,
                   COUNT(checkin_id) AS days_present,
                   SUM(TIMESTAMPDIFF(HOUR, checkin_time, checkout_time)) AS total_hours
            FROM attendance
            GROUP BY staffid
        ) a ON s.staffid = a.staffid
        LEFT JOIN (
            SELECT staff_id,
                   SUM(hours) AS total_overtime
            FROM overtime
            WHERE status='Approved'
            GROUP BY staff_id
        ) o ON s.staffid = o.staff_id
        JOIN login l ON s.staffid = l.staffid
        WHERE l.usertype = 'staff'
    """)
    records = cursor.fetchall()
    conn.close()
    return render_template("salary_report.html", records=records)

# ---------------- RUN APP ----------------
if __name__ == '__main__':
    app.run(debug=True, port=5000)

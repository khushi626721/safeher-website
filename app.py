import os
from flask import Flask, render_template, request, session, redirect, url_for, jsonify, g
from database import connect_db
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from functools import wraps

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY")
serializer = URLSafeTimedSerializer(
    app.secret_key,
    salt="women-safety-api"
)
from flask import g

def token_required(function):

    @wraps(function)
    def decorated(*args, **kwargs):

        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return jsonify({
                "success": False,
                "message": "Authentication token missing."
            }), 401

        token = auth_header.split(" ", 1)[1]

        try:
            data = serializer.loads(token, max_age=3600)
            g.user_id = data["user_id"]

        except SignatureExpired:
            return jsonify({
                "success": False,
                "message": "Token expired. Please login again."
            }), 401

        except (BadSignature, KeyError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid authentication token."
            }), 401

        return function(*args, **kwargs)

    return decorated


CORS(
    app,
    resources={r"/*": {
        "origins": [
            "https://khushi626721.github.io",
            "http://localhost:5500",
            "http://127.0.0.1:5500"
        ]
    }},
    allow_headers=["Content-Type", "Authorization"],
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    supports_credentials=True
)
   
# Admin Token Authentication
def admin_token_required(function):

    @wraps(function)
    def decorated(*args, **kwargs):

        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return jsonify({
                "success": False,
                "message": "Admin authentication token missing."
            }), 401

        token = auth_header.split(" ", 1)[1]

        try:
            data = serializer.loads(token, max_age=3600)

            if data.get("role") != "admin":
                return jsonify({
                    "success": False,
                    "message": "Admin access required."
                }), 403

            g.admin_id = data["admin_id"]

        except (BadSignature, SignatureExpired, KeyError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid or expired admin token."
            }), 401

        return function(*args, **kwargs)

    return decorated


# Home Page
@app.route("/")
def home():
    return render_template("index.html")


# Register Page
@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        connection = None
        cursor = None

        try:
            connection = connect_db()
            cursor = connection.cursor()

            query = """
                INSERT INTO users (name, email, password, phone)
                VALUES (%s, %s, %s, %s)
            """

            cursor.execute(query, (name, email, hashed_password, phone))
            connection.commit()

            message = "Registration Successful! Please Login."

        except Exception as error:
          message = "Registration failed. Please try again later."  

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("register.html", message=message)
# API Register for GitHub Pages
@app.route("/api/register", methods=["POST"])
def api_register():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip()
    phone = data.get("phone", "").strip()
    password = data.get("password", "")

    if not all([name, email, phone, password]):
        return jsonify({
            "success": False,
            "message": "Please fill all fields."
        }), 400

    hashed_password = generate_password_hash(password)

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        query = """
            INSERT INTO users (name, email, password, phone)
            VALUES (%s, %s, %s, %s)
        """

        cursor.execute(query, (name, email, hashed_password, phone))
        connection.commit()

        return jsonify({
            "success": True,
            "message": "Registration successful! Please login."
        }), 201

    except Exception:
        return jsonify({
            "success": False,
            "message": "Registration failed. Please check your details or try again."
        }), 400

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

# Login Page
@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""

    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        connection = None
        cursor = None

        try:
            connection = connect_db()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(user["password"], password):
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]

                return redirect(url_for("dashboard"))

            message = "Invalid Email or Password!"

        except Exception as error:
            message = "Login failed. Please try again later."
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("login.html", message=message)
# API Login for GitHub Pages
@app.route("/api/login", methods=["POST"])
def api_login():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "success": False,
            "message": "Email and password are required."
        }), 400

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, name, email, password FROM users WHERE email = %s",
            (email,)
        )

        user = cursor.fetchone()

        if not user or not check_password_hash(user["password"], password):
            return jsonify({
                "success": False,
                "message": "Invalid email or password."
            }), 401

        token = serializer.dumps({
            "user_id": user["id"]
        })

        return jsonify({
            "success": True,
            "message": "Login successful!",
            "token": token,
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"]
            }
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Login failed. Please try again."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

# Admin Login
@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    message = ""

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        connection = None
        cursor = None

        try:
            connection = connect_db()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM admin WHERE username = %s",
                (username,)
            )

            admin = cursor.fetchone()

            if admin and check_password_hash(admin["password"], password):

                session["admin_id"] = admin["id"]
                session["admin_username"] = admin["username"]

                return redirect(url_for("admin_dashboard"))

            message = "Invalid Admin Username or Password!"

        except Exception as error:
            message = "Admin login failed. Please try again later."

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("admin_login.html", message=message)
# API: Admin Login
@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():

    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({
            "success": False,
            "message": "Username and password are required."
        }), 400

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, username, password FROM admin WHERE username = %s",
            (username,)
        )

        admin = cursor.fetchone()

        if not admin or not check_password_hash(admin["password"], password):
            return jsonify({
                "success": False,
                "message": "Invalid admin username or password."
            }), 401

        token = serializer.dumps({
            "admin_id": admin["id"],
            "role": "admin"
        })

        return jsonify({
            "success": True,
            "message": "Admin login successful!",
            "token": token
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Admin login failed. Please try again."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# Emergency Contacts Page
@app.route("/contacts", methods=["GET", "POST"])
def contacts():
    if "user_id" not in session:
        return redirect(url_for("login"))

    message = ""
    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            name = request.form["contact_name"].strip()
            number = request.form["contact_number"].strip()

            cursor.execute(
                """
                INSERT INTO emergency_contacts
                (user_id, contact_name, contact_number)
                VALUES (%s, %s, %s)
                """,
                (session["user_id"], name, number)
            )

            connection.commit()
            message = "Emergency Contact Saved Successfully!"

        cursor.execute(
            """
            SELECT * FROM emergency_contacts
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (session["user_id"],)
        )

        contact_list = cursor.fetchall()

        return render_template(
            "contacts.html",
            contacts=contact_list,
            message=message
        )

    except Exception as error:
        return f"Error: {error}"

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
# API: Get and Add Emergency Contacts
@app.route("/api/contacts", methods=["GET", "POST"])
@token_required
def api_contacts():

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":

            data = request.get_json(silent=True) or {}

            name = data.get("contact_name", "").strip()
            number = data.get("contact_number", "").strip()

            if not name or not number:
                return jsonify({
                    "success": False,
                    "message": "Contact name and number are required."
                }), 400

            cursor.execute(
                """
                INSERT INTO emergency_contacts
                (user_id, contact_name, contact_number)
                VALUES (%s, %s, %s)
                """,
                (g.user_id, name, number)
            )

            connection.commit()

            return jsonify({
                "success": True,
                "message": "Emergency contact saved successfully!"
            }), 201

        cursor.execute(
            """
            SELECT id, contact_name, contact_number
            FROM emergency_contacts
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (g.user_id,)
        )

        contacts = cursor.fetchall()

        return jsonify({
            "success": True,
            "contacts": contacts
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to process contacts."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()            

# SOS Alert Page
@app.route("/sos")
def sos():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT contact_name, contact_number
            FROM emergency_contacts
            WHERE user_id = %s
            """,
            (session["user_id"],)
        )

        contacts = cursor.fetchall()

        return render_template(
            "sos.html",
            contacts=contacts,
            user_name=session.get("user_name")
        )

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

# Save SOS History
@app.route("/record-sos", methods=["POST"])
def record_sos():

    if "user_id" not in session:
        return "Please login first!", 401

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO sos_history (user_id, alert_message)
            VALUES (%s, %s)
            """,
            (
                session["user_id"],
                "SOS Demo Button Clicked"
            )
        )

        connection.commit()

        return "SOS Demo History Saved Successfully!"

    except Exception as error:
        return f"Error: {error}", 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
# API: Record SOS Demo
@app.route("/api/record-sos", methods=["POST"])
@token_required
def api_record_sos():

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO sos_history (user_id, alert_message)
            VALUES (%s, %s)
            """,
            (g.user_id, "SOS Demo Button Clicked")
        )

        connection.commit()

        return jsonify({
            "success": True,
            "message": "SOS Demo History Saved Successfully!"
        }), 201

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to save SOS demo history."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# API: View SOS History
@app.route("/api/sos-history", methods=["GET"])
@token_required
def api_sos_history():

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, alert_message, created_at
            FROM sos_history
            WHERE user_id = %s
            ORDER BY created_at DESC
            """,
            (g.user_id,)
        )

        history = cursor.fetchall()

        for record in history:
            if record.get("created_at"):
                record["created_at"] = record["created_at"].isoformat()

        return jsonify({
            "success": True,
            "history": history
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to fetch SOS history."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()            
            
# View SOS History
@app.route("/sos-history")
def sos_history():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = connect_db()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT * FROM sos_history
        WHERE user_id = %s
        ORDER BY created_at DESC
        """,
        (session["user_id"],)
    )

    history = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template("sos_history.html", history=history)

# Delete Emergency Contact
@app.route("/delete-contact/<int:contact_id>", methods=["POST"])
def delete_contact(contact_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM emergency_contacts
            WHERE id = %s AND user_id = %s
            """,
            (contact_id, session["user_id"])
        )

        connection.commit()

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("contacts"))

# API: Delete Emergency Contact
@app.route("/api/contacts/<int:contact_id>", methods=["DELETE"])
@token_required
def api_delete_contact(contact_id):
    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM emergency_contacts
            WHERE id = %s AND user_id = %s
        """, (contact_id, g.user_id))

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "success": False,
                "message": "Contact not found."
            }), 404

        return jsonify({
            "success": True,
            "message": "Contact deleted successfully!"
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to delete contact."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

# User Profile Page
@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    message = ""
    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            name = request.form["name"].strip()
            phone = request.form["phone"].strip()

            cursor.execute(
                "UPDATE users SET name=%s, phone=%s WHERE id=%s",
                (name, phone, session["user_id"])
            )
            connection.commit()

            session["user_name"] = name
            message = "Profile Updated Successfully!"

        cursor.execute(
            "SELECT name, email, phone FROM users WHERE id=%s",
            (session["user_id"],)
        )

        user = cursor.fetchone()

        return render_template(
            "profile.html",
            user=user,
            message=message
        )

    except Exception as error:
        return f"Error: {error}"

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
  # API: User Profile
@app.route("/api/profile", methods=["GET", "PUT"])
@token_required
def api_profile():

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        if request.method == "PUT":

            data = request.get_json(silent=True) or {}

            name = data.get("name", "").strip()
            phone = data.get("phone", "").strip()

            if not name or not phone:
                return jsonify({
                    "success": False,
                    "message": "Name and phone are required."
                }), 400

            cursor.execute(
                "UPDATE users SET name=%s, phone=%s WHERE id=%s",
                (name, phone, g.user_id)
            )

            connection.commit()

        cursor.execute(
            "SELECT id, name, email, phone FROM users WHERE id=%s",
            (g.user_id,)
        )

        user = cursor.fetchone()

        return jsonify({
            "success": True,
            "user": user
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to process profile."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# API: Submit Feedback
@app.route("/api/feedback", methods=["POST"])
@token_required
def api_feedback():

    data = request.get_json(silent=True) or {}
    feedback_text = data.get("feedback_text", "").strip()

    if not feedback_text:
        return jsonify({
            "success": False,
            "message": "Please enter feedback."
        }), 400

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO feedback (user_id, feedback_text)
            VALUES (%s, %s)
            """,
            (g.user_id, feedback_text)
        )

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Thank you! Your feedback has been submitted."
        }), 201

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to submit feedback."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()          

# Feedback Page
@app.route("/feedback", methods=["GET", "POST"])
def feedback():

    if "user_id" not in session:
        return redirect(url_for("login"))

    message = ""
    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        if request.method == "POST":
            feedback_text = request.form["feedback_text"].strip()

            if feedback_text:
                cursor.execute(
                    """
                    INSERT INTO feedback (user_id, feedback_text)
                    VALUES (%s, %s)
                    """,
                    (session["user_id"], feedback_text)
                )

                connection.commit()
                message = "Thank you! Your feedback has been submitted."

        return render_template(
            "feedback.html",
            message=message
        )

    except Exception as error:
        return f"Error: {error}"

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

# Safety Tips Page
@app.route("/safety-tips")
def safety_tips():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("safety_tips.html")

# Emergency Helplines Page
@app.route("/helplines")
def helplines():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("helplines.html")
# API: Admin Dashboard
@app.route("/api/admin/dashboard", methods=["GET"])
@admin_token_required
def api_admin_dashboard():

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT COUNT(*) AS total_users FROM users")
        total_users = cursor.fetchone()["total_users"]

        cursor.execute("""
            SELECT id, name, email, phone
            FROM users
            ORDER BY id DESC
        """)
        users = cursor.fetchall()

        cursor.execute("""
            SELECT feedback.id, feedback.feedback_text,
                   feedback.created_at, users.name
            FROM feedback
            JOIN users ON feedback.user_id = users.id
            ORDER BY feedback.created_at DESC
        """)
        feedbacks = cursor.fetchall()

        cursor.execute("""
            SELECT sos_history.id, sos_history.alert_message,
                   sos_history.created_at, users.name
            FROM sos_history
            JOIN users ON sos_history.user_id = users.id
            ORDER BY sos_history.created_at DESC
        """)
        sos_records = cursor.fetchall()

        for record in feedbacks:
            if record.get("created_at"):
                record["created_at"] = record["created_at"].isoformat()

        for record in sos_records:
            if record.get("created_at"):
                record["created_at"] = record["created_at"].isoformat()

        return jsonify({
            "success": True,
            "total_users": total_users,
            "users": users,
            "feedbacks": feedbacks,
            "sos_records": sos_records
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to load admin dashboard."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

# Admin Dashboard
@app.route("/admin")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("login"))

    connection = connect_db()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total_users FROM users")
    total_users = cursor.fetchone()["total_users"]

    cursor.execute("SELECT * FROM users ORDER BY id DESC")
    users = cursor.fetchall()

    cursor.execute("""
        SELECT feedback.*, users.name
        FROM feedback
        JOIN users ON feedback.user_id = users.id
        ORDER BY feedback.created_at DESC
    """)
    feedbacks = cursor.fetchall()

    cursor.execute("""
        SELECT sos_history.*, users.name
        FROM sos_history
        JOIN users ON sos_history.user_id = users.id
        ORDER BY sos_history.created_at DESC
    """)
    sos_records = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        users=users,
        feedbacks=feedbacks,
        sos_records=sos_records
    )

# Dashboard Page
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
    "dashboard.html",
    session_user_name=session.get("user_name")
)   


# Logout
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
 app.run(debug=False)   
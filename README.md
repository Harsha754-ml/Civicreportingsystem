# Civic Reporting System

A web application for students to report civic issues on campus and for administrators to manage them.

## Features

*   **Student Portal:**
    *   User registration and login.
    *   Submit reports with category, location, description, and an optional image.
    *   View the status of their own submitted reports.
*   **Admin Dashboard:**
    *   Secure login for administrators.
    *   View all submitted reports from all users.
    *   Update the status of each report (`Submitted`, `In Review`, `Working`, `Completed`).
    *   Assign reports to relevant teams (`Maintenance`, `IT`, `Cleaning`).
*   **API:**
    *   Flask-based backend.
    *   JWT for authentication.
    *   SQLite database to store user and report data.
    *   Image uploads are stored on the server.
*   **Frontend:**
    *   A clean, responsive single-page application for students.
    *   A separate, feature-rich dashboard for administrators.
    *   Dark mode support.

## Project Structure

```
.
├── .gitignore
├── Admin.html      # Admin dashboard page
├── app.py          # Flask backend (API, database, logic)
├── index.html      # Student-facing login, registration, and reporting page
└── uploads/        # Directory for user-uploaded images (created automatically)
```

## Setup and Installation

This project uses Python and Flask.

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd <repository-directory>
    ```

2.  **Create a virtual environment:**
    ```bash
    python -m venv .venv
    source .venv/bin/activate  # On Windows, use `.venv\Scripts\activate`
    ```

3.  **Install dependencies:**
    The required Python packages are Flask, Flask-CORS, Flask-Bcrypt, and Flask-JWT-Extended.
    ```bash
    pip install Flask Flask-Cors Flask-Bcrypt Flask-JWT-Extended
    ```

4.  **Configure Environment Variables (Optional):**
    The application can be configured via environment variables. You can create a `.env` file or set them directly.

    *   `JWT_SECRET_KEY`: A long, random string for signing authentication tokens.
    *   `SECRET_KEY`: A long, random string for other security purposes.
    *   `UPLOAD_FOLDER`: Path to the folder for image uploads (defaults to `uploads`).
    *   `DB_FILE`: Path to the SQLite database file (defaults to `reports.db`).
    *   `INITIAL_ADMIN_USN`, `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_PASSWORD`: Credentials for creating a default admin user on the first run.

5.  **Run the application:**
    ```bash
    python app.py
    ```
    The application will be available at `http://127.0.0.1:5000`.

## Usage

1.  **Students:**
    *   Open `http://127.0.0.1:5000` (or `index.html`) in your browser.
    *   Register for a new account using your USN (University Serial Number).
    *   Log in to submit new reports or view your existing ones.

2.  **Administrators:**
    *   To access the admin panel, you must be logged in as a user with the `admin` role.
    *   After an admin logs in on the main page, they will be automatically redirected to `Admin.html`.
    *   Here, you can view all reports and update their status or assignment.
    *   To create an admin, you can either set the `INITIAL_ADMIN_*` environment variables before the first run or manually update a user's role in the `users` table in the `reports.db` database.

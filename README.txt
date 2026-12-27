SMART CURRICULUM - UPDATED PROTOTYPE

Included improvements:
- Existing registration, login, activity CRUD, completion, profile, report and calendar features retained.
- Fixed Edit Activity subject field to use subject_name from the database query.
- Dashboard search across title, description and subject; filter by Pending/Completed.
- Dashboard deadline reminders for overdue and due-today activities.
- Subject overview page with per-student activity counts.
- Deadline input validation and refreshed responsive dashboard styling.
- Added a non-destructive MySQL schema.sql and safe seed_demo.py placeholder.

SETUP
1. Extract this ZIP into a new folder, e.g. Smart_Curriculum_Updated.
2. Keep your existing .env file private. Copy it into the extracted project folder.
   Do NOT upload or share .env. If needed, use .env.example as a template.
3. Install dependencies: pip install -r requirements.txt
4. Ensure MySQL is running and the smart_curriculum database/tables exist.
5. Run: python app.py
6. Open: http://127.0.0.1:5000

IMPORTANT
- This package does not include database passwords or student data.
- schema.sql uses CREATE TABLE IF NOT EXISTS; review before running against a production database.
- Flask debug mode is retained for local development only. Disable debug mode before public deployment.
- The app currently expects the existing users, subjects, assignments and results table structure.


NEW IN THIS VERSION
- Activity priority: High, Medium, Low (existing databases are upgraded automatically when the app connects).
- Study Planner page: view pending activities ordered by deadline and priority.
- Existing activities receive Medium priority automatically.

IMPORTANT
- Keep your own .env file in this project folder. It is intentionally not included in the ZIP.
- Do not upload or share your .env file.

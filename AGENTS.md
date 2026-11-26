# TaskFlow Pro rules

## Stack (do not change without asking me)

- frontend/: React + Vite, JavaScript, Tailwind CSS, React Router, Axios, @dnd-kit, socket.io-client, Recharts
- backend/: Python 3.12, Flask app factory, Blueprints, SQLAlchemy, Flask-Migrate, Flask-JWT-Extended, Flask-Limiter, Flask-SocketIO (async_mode="threading"), simple-websocket, psycopg 3, gunicorn
- Database: PostgreSQL (Neon). Tests use in-memory SQLite.
- Deploy: one Docker web service on Render. Flask serves the built React app.
- Do not use eventlet or gevent.

## Security

- Never hardcode, print or commit secrets. Read them from environment variables.
- Keep .env in .gitignore. Provide .env.example with placeholders only.
- Check authentication AND board permission on the server for every request and socket event.
- Validate all input. Never return password hashes or stack traces.

## Working style

- Build only the phase I ask for. Do not start the next one.
- I am a student with basic Python and Java. Explain new concepts in simple English.
- After each phase: run tests, run the frontend build, fix errors, then list changed files and how I can test them.
- Never delete or weaken a test just to make it pass.
- Do not run git push. I will push myself.
- Windows 11 is the development machine. Shell scripts must use LF line endings.

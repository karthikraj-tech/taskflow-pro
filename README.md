# TaskFlow Pro – Collaborative Task Management

TaskFlow Pro is a full-stack task management web application designed to help individuals and teams organize projects, manage tasks, and collaborate through a structured Kanban workflow.

Built with React, Flask, and PostgreSQL, the application provides secure authentication, team-based task management, and a responsive user interface.

## 🚀 Features

- **User Authentication** – Secure user registration and login.
- **Team Management** – Organize users into collaborative workspaces.
- **Board Management** – Create and manage task boards.
- **Task Management** – Create, update, organize, and manage tasks.
- **Kanban Workflow** – Manage tasks through a visual Kanban board.
- **Access Control** – Role-based permissions and owner-controlled member removal.
- **Responsive UI** – Designed for desktop and mobile devices.
- **Database Migrations** – Manage database schema changes using Flask-Migrate.
- **Production Deployment** – Docker-based deployment configuration for Render.

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, JavaScript, Vite |
| Backend | Python, Flask |
| API | REST API |
| Database | Neon PostgreSQL |
| ORM | Flask-SQLAlchemy |
| Authentication | Flask-JWT-Extended |
| Database Migration | Flask-Migrate |
| Containerization | Docker |
| Web Server | Gunicorn |
| Deployment | Render |
| Version Control | Git & GitHub |

## 🏗️ Project Architecture

```text
TaskFlow Pro
│
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── routes/
│   │   └── config.py
│   ├── migrations/
│   ├── tests/
│   ├── requirements.txt
│   └── wsgi.py
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── vite.config.js
│
├── docs/
├── Dockerfile
├── start.sh
├── .dockerignore
├── .env.example
└── README.md
```

## ⚙️ Getting Started

Follow these instructions to run TaskFlow Pro locally.

### Prerequisites

- Python 3.12+
- Node.js 22+
- npm
- Git
- PostgreSQL database (or a Neon PostgreSQL database)

### 1. Clone the Repository

```bash
git clone https://github.com/karthikraj-tech/taskflow-pro.git

cd taskflow-pro
```

### 2. Configure Environment Variables

Create a `.env` file using `.env.example` as a reference.

Configure the following variables:

```env
FLASK_ENV=development
SECRET_KEY=your-secret-key
JWT_SECRET_KEY=your-jwt-secret
DATABASE_URL=your-postgresql-connection-string
APP_ORIGIN=http://localhost:5173
```

Never commit your `.env` file or expose database credentials and secret keys.

### 3. Backend Setup

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run database migrations:

```bash
flask db upgrade
```

Start the Flask backend using the project's configured development entry point.

### 4. Frontend Setup

Open another terminal:

```bash
cd frontend

npm install

npm run dev
```

Open the local frontend URL displayed by Vite in your browser.

## 🌐 Production Deployment

TaskFlow Pro is configured for Docker-based deployment on Render.

### Deployment Stack

- GitHub – Source code repository.
- Render – Web service hosting.
- Neon – PostgreSQL database hosting.
- Docker – Application containerization.

### Deployment Configuration

1. Connect the GitHub repository to Render.
2. Select the `main` branch.
3. Choose Docker as the runtime.
4. Configure the production environment variables.
5. Set the health check path to `/api/health`.
6. Deploy the application.

### Production Environment Variables

```env
FLASK_ENV=production
SECRET_KEY=your-production-secret
JWT_SECRET_KEY=your-production-jwt-secret
DATABASE_URL=your-neon-production-connection-string
APP_ORIGIN=https://your-service.onrender.com
```

Generate independent secret keys and keep all production credentials inside the Render dashboard.

## 🧪 Testing

Backend tests:

```bash
cd backend

pytest
```

Frontend production build:

```bash
cd frontend

npm run build
```

## 🔒 Security

- Environment-based configuration.
- Secure production cookie settings.
- Separate application and JWT secret keys.
- CORS origin restrictions.
- Production security headers.
- Database credentials excluded from source control.

## 📌 Future Improvements

- Real-time collaborative updates using Socket.IO.
- Drag-and-drop task management.
- Advanced task filtering and search.
- Notifications and activity tracking.
- Additional collaboration features.

## 👨‍💻 Author

**Karthikraj S.**

Computer Science and Engineering Student

GitHub: [@karthikraj-tech](https://github.com/karthikraj-tech)

LinkedIn: [Karthikraj S.](https://linkedin.com/in/karthikraj-s-22725a33a)

---

⭐ If you find this project interesting, consider giving the repository a star.

**TaskFlow Pro – Organize. Collaborate. Achieve.**

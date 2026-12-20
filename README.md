# SCUPI ONLINE JUDGE SYSTEM

Version: 2.2.0

**[Changelog](./CHANGELOG.md)**

**[中文README文档](./README.zh-CN.md)**

---

## I. Project Description

### Project Background

Since the establishment of the Computer Science and Technology major at Sichuan University-Pittsburgh Institute (SCUPI) in 2022, the institute has lacked an Online Judge (OJ) system tailored specifically for computer science courses. Although most courses utilize Blackboard as an online assignment submission platform, Blackboard is primarily designed for traditional text-based assignments and is inadequate for programming assignments. This limitation is particularly noticeable in courses such as Algorithms and Data Structures, Programming Language Learning, and Computer Systems Foundations, where students need instant feedback on their programming results and performance. Consequently, several issues have arisen, such as subjective grading by teaching assistants. Therefore, there is an urgent need at SCUPI for a dedicated OJ system to better support programming teaching and practice, helping students validate and improve their coding skills. After extensive discussions with faculty and students and understanding their requirements, this project was initiated.

### Main Features

The 1.0.0 version implemented basic CRUD functionalities for course-based assignments, supporting question types such as multiple-choice (including multiple answers), short-answer, and programming problems. The programming problems support multi-file submissions within the same directory, currently accepting cpp and java languages. It allows setting command-line arguments, standard input, and time/memory constraints, meeting the requirements of courses like programming languages, data structures, and algorithms. Short-answer questions only support manual grading in version 1.0.0.

In version 2.0.0, the platform integrates a dynamic AI-assisted evaluation system capable of intelligently grading programming problems based on code style and implementation. The AI scores and comments are a reference and do not count towards the student's score. The platform also provides a comprehensive API key management system and designed AI evaluation templates supporting multiple generative AI platforms, including ChatGPT, Deepseek, Gemini, etc.

### Special  Thanks

The successful development and implementation of this project would not have been possible without the invaluable contributions and diligent efforts of several senior SCUPI students. They dedicated a great deal of effort to crucial aspects of the project, including key module design, code architecture, and technical documentation.

I would like to extend our sincerest gratitude to the following key contributors (in no particular order):

- [@LinZiyang666](https://github.com/LinZiyang666)
- [@cysgynn](https://github.com/cysgynn)
- [@s1050775697](https://github.com/s1050775697)

Their hard work laid a solid foundation for the success of this project.

Additionally, the following are the legacy repositories of SCUPI-online-judge:

- **Original Frontend Repository:** [LinZiyang666/SCUPIOJ-Front-End](https://github.com/LinZiyang666/SCUPIOJ-Front-End)
- **Original Backend Repository:** [LinZiyang666/SCUPI-online-judge-system](https://github.com/LinZiyang666/SCUPI-online-judge-system)

## II. Technology Stack

### Frontend Technology Stack

- **Development:** Vue3, TypeScript, Naive UI, Vue Router, Pinia, Axios, Vite, pnpm

### Backend  Technology Stack

- **Development:** Django, Django REST framework, JWT, Celery + Redis (asynchronous judging and AI review), Docker (judge sandbox), pytest.
- **Deployment and Maintenance:** Apache/Nginx, uWSGI, MySQL (basic database knowledge required, no detailed SQL needed; familiarity with phpMyAdmin usage).

## III. Development Environment Setup (Windows)

Install these first: Python 3.13, Node.js 18, pnpm 8, [Docker Desktop](https://www.docker.com/products/docker-desktop/), and MySQL 8 ([WampServer](https://www.wampserver.com/en/) works). For a quick trial you can skip MySQL by setting `DB_ENGINE=sqlite` and `DB_NAME=db.sqlite3` in `.env`.

1. Get the code and install the backend dependencies

   ```shell
   git clone https://github.com/Loxilante/SCUPI-online-judge.git
   cd SCUPI-online-judge/backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```

2. Copy `.env.example` to `.env` and fill it in. `DJANGO_SECRET_KEY` and `FIELD_ENCRYPTION_KEYS` are required; the file shows how to generate them. Set `DJANGO_DEBUG=true` for local development.

   `.env` is never committed. `FIELD_ENCRYPTION_KEYS` encrypts the AI API keys stored in the database. Back it up separately: without it, the stored keys cannot be recovered.

3. Create the MySQL database and account (matching `.env`, with the `utf8mb4` character set), then create the tables and the first accounts

   ```shell
   python manage.py migrate
   python manage.py init_site --demo
   ```

   `init_site` creates the administrator `admin` and prints its random password once. To choose the password yourself, set the `OJ_ADMIN_PASSWORD` environment variable first. `--demo` also creates a demo teacher and student, and only works with `DJANGO_DEBUG=true`.

4. Start Docker Desktop and build the judge sandbox image (rebuild it after changing `sandbox/`)

   ```shell
   docker build -t scupioj-sandbox sandbox
   ```

5. Start the backend. `start.bat` starts Redis, the judge worker and the web server. You can also run them one by one:

   ```shell
   docker compose up -d
   celery -A scupioj worker -l info -Q judge,ai --pool=threads --concurrency=4
   python manage.py runserver
   ```

   Without a worker, programming submissions stay `pending`.

6. Start the frontend. It connects to `http://127.0.0.1:8000` by default, which you can change in `.env.development`

   ```shell
   cd ../frontend
   pnpm install
   pnpm dev
   ```

### Tests

```shell
cd backend
python -m pytest
```

`tests/test_sandbox.py` runs hostile and broken programs in the real sandbox, and is skipped when Docker or the image is missing. GitHub Actions runs every test on each push to `main` and each pull request, see [`ci.yml`](./.github/workflows/ci.yml).

### Production deployment

- `.env`: set `DJANGO_DEBUG=false`, and set `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` to your real domains, for example `CORS_ALLOWED_ORIGINS=https://oj.example.com`.
- Run judging and AI review as two workers, supervised by systemd or similar. Keep the judge concurrency at or below the number of CPU cores, otherwise timing becomes unreliable:

  ```shell
  celery -A scupioj worker -n judge@%h -l info -Q judge --concurrency=2
  celery -A scupioj worker -n ai@%h -l info -Q ai --concurrency=4
  ```

- An account that can use Docker is equivalent to root. Run the judge worker under its own account, and do not add the web server's account to the `docker` group. If you can, put the judge worker on a separate machine.
- Redis must only listen on localhost or a private network.
- Serve `/media/` from `backend/media` with Nginx or Apache.
- After a queue or worker failure, run `python manage.py rejudge --unfinished` to judge the unfinished submissions again. `python manage.py rejudge 12 34` rejudges specific submissions and overwrites any manual grading on them.

### Upgrading from 2.2.0 or earlier

Earlier versions did not track migration files, and had `SECRET_KEY` and the database password in public code, so the upgrade needs extra steps. **Back up the database first.**

1. Stop the backend and the three old sandbox containers, update the code, and install the dependencies.
2. In `assignment/migrations` and `course/migrations`, delete the migration files that are not part of this repository (`git status` lists them). Keep only `0001_initial.py`, `0002_*.py` and `__init__.py`.
3. Fill in `.env` as described above. The old `SECRET_KEY`, database password and initial account passwords are all public, so replace every one of them. Everyone has to sign in again after `SECRET_KEY` changes.
4. Run `python manage.py migrate --plan`. If `assignment.0001_initial` or `course.0001_initial` is listed, it was never recorded: run `python manage.py migrate --fake-initial`. Otherwise run `python manage.py migrate`.
5. Build the sandbox image, start Redis and both workers, then start the web server. Update the frontend at the same time.

The migration copies the courses, which used to be user groups, into their own table. The old groups are kept, and you can delete them in `/admin/` once you have checked the result. It also adds a number to assignments that share a name within a course, and encrypts the stored AI API keys. Revoke any API key that was ever committed or logged.

## IV. Architecture Description

This project adopts a frontend-backend separated architecture, with communication via APIs.

### Frontend Architecture

#### Soybean Admin

### Backend Architecture

#### MVT (Model-View-Template)

- **Model:** Manages the application's data logic, rules, and structure. Thanks to Django ORM, database structure design is simplified and implemented in each Django app's `model.py`.
- **View:** Presents data (model) to users. Located in each Django app’s `view.py`; views communicate with the frontend through RESTful APIs.
- **Template:** Renders the user interface (not applicable here due to frontend-backend separation).

### Judging Flow

1. When a student submits a programming problem, the backend validates the language and file names, saves the submission, puts it in the Redis queue and returns 202 immediately.
2. The judge worker (the Celery `judge` queue) starts one disposable Docker container for the compilation and one for each test case. The containers are read-only and have no network. Code and input go in through stdin, and the output is compared with the answer outside the container. See `backend/assignment/judging/` and `backend/sandbox/`.
3. If AI is enabled for the problem, the `ai` queue then calls the platform the teacher configured and adds the reference scores and comment to the submission.
4. The frontend polls the status of the submission: `pending` (queued) → `judging` → `reviewing` (scored, waiting for the AI review) → `done`. `error` means a system failure and does not use up an attempt.

The endpoints are described in [`api_document.md`](./backend/api_document.md) (Chinese).

### Database Design

The database structure used: ![database](./backend/media/images/database.png)

New database structure in version 2.0.0: ![database2](./backend/media/images/database2.png)
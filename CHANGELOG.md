# Changelog

All notable changes to this project will be documented in this file.

**[中文更新日志](./CHANGELOG.zh-CN.md)**

---

## [Unreleased]

Read the [upgrade steps](./README.md#upgrading-from-220-or-earlier) in the README first. The API has breaking changes, so update the frontend and backend together.

### Security
- Fixed path traversal through the file names of a submission.
- Rewrote the judge sandbox. Every compilation and every test case runs in a new container with no network, a read-only file system, a non-root user, and limits on memory, processes and output. Expected outputs no longer enter the container.
- `SECRET_KEY`, the database password, `DEBUG` and the domains are now read from `.env`. `init_site` no longer creates accounts with weak passwords. AI API keys are encrypted in the database.
- The image, AI settings and submission endpoints now check that the problem belongs to the course and assignment, and that the user is a member of the course.
- Student code is treated as data in the AI prompt, and the scores returned by the AI are range-checked.
- The frontend no longer stores passwords in the browser. Changing a password signs out every device.

### Changed
- Programming problems are judged asynchronously: submitting returns 202 and the frontend polls for the result. Added endpoints for submission status and pretest results (45, 46).
- Time limits use CPU time. Time limit, memory limit, output limit and runtime errors are reported separately. Compilation has a time limit.
- The AI style and implementation scores are labelled as a reference and do not count towards the score. AI reviews no longer include earlier conversations.
- Courses are no longer stored as user groups. Assignment names must be unique within a course.
- Authentication only uses JWT, and role changes take effect immediately. Logging out requires the refresh token.
- Code, problem statements and answers are stored as JSON. The old `<-&…&->` format can still be read.
- The entry class of Java programs must be `Main`.
- The frontend development server connects to a local backend by default instead of the production service.

### Fixed
- Deleting several test cases only deleted the first one.
- The server returned 500 when the sandbox was unreachable.
- Grading or deleting a submission could affect the wrong record.
- The test case dialog kept the cases of the previous problem, and opened the wrong cases for problems with the same title.
- The code in the editor was lost after submitting.
- The submission limit could be bypassed with concurrent requests, and leaving it empty caused an error.
- The number of queries on list and score pages grew with the number of students.

### Engineering
- Added backend tests and GitHub Actions, tracked the migration files, pinned the backend dependencies, and fixed the outdated frontend lock file.
- Split up `assignment/views.py`, merged the duplicated sandbox code, removed unused files, and typed the frontend API layer.

---

## [2.2.0] - 2025-07-01

### Added
- Extended the AI proxy service to support several new platforms: Anthropic Claude, Doubao, Alibaba Qwen, and Tencent Hunyuan.

---

## [2.1.3] - 2025-06-29

### Added
- Added loading spinner for drawers and problem detail page to improve user experience during data fetching.

### Improved
- Adjusted the component layout on the settings page.

---

## [2.1.2] - 2025-06-26

### Fixed
- Fixed the display of error messages.
- Fixed the back-end judging logic for text problems.

---

## [2.1.1] - 2025-06-25

### Fixed
- Fixed a bug that prevented problems from being deleted.
- Resolved an issue where API requests for problems with identical names could return one same data.

---

## [2.1.0] - 2025-06-24

### Changed

- Merged the frontend and backend repositories into a single Monorepo.

---

## [2.0.1] - 2025-06-24

### Added
- Added a regular check to validate the result of regex search for AI's output.

### Fixed
- Fixed an issue where the allow_ai option was incorrectly displayed for choice problems.
- Resolved a bug in the backend auto-judging logic for choice problems and text problems.

---

## [2.0.0] - 2025-06-20

### Added
- **Complete API Key Management System**: Integrated into a new "System Settings" page, this feature allows users (teachers and above) to perform CRUD operations on their AI platform keys. Critical actions are secured with password verification, and keys are desensitized on the frontend for security.
- **On-Demand AI Evaluation**: Teachers can now enable or disable AI-assisted grading on a per-question basis. This includes assigning a specific api key to each question, enabling the flexibility to use different AI models for different problems.
- **Smart & Flexible Prompt Generation**: A new system allows teachers to set configurable scoring parameters and guidelines for each question. The system then automatically combines these settings with pre-built templates and question content to generate tailored prompts for the AI.
- **Context-Aware AI Interaction**: Implemented an `AI-History` model to persist the interaction history for each question separately. This context is automatically loaded in subsequent requests to ensure grading consistency and stability over multiple turns.
- **Multi-Platform AI Proxy Service**: A new `ai_sandbox` Docker container acts as a universal proxy. It can dynamically select the appropriate platform SDK based on request parameters, making the system highly extensible for integrating new AI services in the future.

---

## [2.0.0-alpha] - 2025-04-09

### Added
- Implemented a basic Docker sandbox for AI-powered code evaluation. (Note: Not yet integrated with the project backend).
- Utilizes the `gpt-4o` model via the OpenAI platform to perform code scoring.
- Created a pre-built prompt for AI-driven code review.
- Introduced 5 configurable parameters for scoring related to code implementation and code style.


---

## [1.0.0] - 2024-03-22

### Added
- Implemented basic CRUD (Create, Read, Update, Delete) functionalities for course-based assignments.
- Added support for multiple question types:
    - **Multiple-choice:** Supports both single and multiple correct answers.
    - **Short-answer:** Supports manual grading only in this version.
    - **Programming:**
        - Supports `cpp` and `java` languages with multi-file submissions (within the same directory).
        - Allows configuration of command-line arguments, standard input, time limits, and memory limits.


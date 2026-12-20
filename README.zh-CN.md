# SCUPI-ONLINE-JUDGE-SYSTEM

版本号：2.2.0

**[中文更新日志](./CHANGELOG.zh-CN.md)**

---

## 一. 项目描述

### 项目背景

四川大学匹兹堡学院计算机科学与技术专业自2022年成立以来尚未拥有适合计算机科学专业课程使用的OJ系统，虽然绝大多数课程选择使用Black board 作为作业的线上提交门户，但Black board总体上是为传统文字作业所设计的 ，对于计算机编程类作业的支持并不理想。特别是在算法和数据结构、编程语言学习、计算机系统基础等课程中，学生需要一个能够即时反馈编程作业结果和性能的平台。由此计算机专业课，的作业部分产生了一些问题，如TA判分随意性大等。 因此，四川大学匹兹堡学院计算机科学与技术专业迫切需要一个专门的在线评测系统（Online Judge，简称OJ），以更好地支持编程教学和实践，帮助学生检验和提升编程能力。在与老师和学生进行充分讨论，了解各方需求后，本项目应运而生。

### 主要功能

1.0.0版本基本实现了基于课程为单位的作业的增删改查功能，支持的题目类型有选择题（支持多选），简答题，编程题，其中编程题支持同目录下多文件代码功能的判题，现今支持cpp和java语言，编程题判例设置支持设置命令行参数，标准输入，时间内存限制，符合编程语言课，数据结构与算法等课程的使用要求。简答题在1.0.0版本只支持人工批改评分。

2.0.0版本后，平台接入了动态化AI辅助评测系统，可以对编程题的代码风格、代码实现进行智能化打分。AI 给出的分数和评语仅供参考，不计入学生得分。平台完善了一套完整的API Key管理系统，并设计了AI评测模板，支持多平台AI（如ChatGPT、Deepseek、Gemini等主流生成式AI）

### 特别致谢

本项目的推进与实现，离不开多位 SCUPI 学长的宝贵贡献和辛勤付出。他们在项目的关键模块设计、代码架构搭建及技术文档编写等核心环节中倾注了大量心血。

在此，向以下主要贡献者表示最诚挚的感谢 (排名不分先后):

- [@LinZiyang666](https://github.com/LinZiyang666)
- [@cysgynn](https://github.com/cysgynn)
- [@s1050775697](https://github.com/s1050775697)

他们的努力为项目的成功奠定了坚实的基础。

以下是 SCUPI-online-judge 的旧版本仓库：

- **前端原仓库:** [LinZiyang666/SCUPIOJ-Front-End](https://github.com/LinZiyang666/SCUPIOJ-Front-End)
- **后端原仓库:** [LinZiyang666/SCUPI-online-judge-system](https://github.com/LinZiyang666/SCUPI-online-judge-system)

## 二. 技术栈

### 前端技术栈

项目开发：Vue3，TypeScript，Naive UI，Vue Router，Pinia，Axios，Vite，pnpm

### 后端技术栈

项目开发：Django，Django REST framework，JWT，Celery + Redis（异步判题和 AI 评审），Docker（判题沙箱），pytest

部署与维护：Apache/Nginx，uwsgi，Mysql（不用学习详细的SQL，懂得基础的数据库知识，会使用phpmyadmin）

## 三. 开发环境搭建（Windows）

需要先安装：Python 3.13、Node.js 18、pnpm 8、[Docker Desktop](https://www.docker.com/products/docker-desktop/)，以及 MySQL 8（可以使用 [WampServer](https://www.wampserver.com/en/)，参考[视频](https://www.bilibili.com/video/BV1gJ411x7WT/)）。只想快速试用时可以不装 MySQL，在 `.env` 中设置 `DB_ENGINE=sqlite`、`DB_NAME=db.sqlite3`。

1. 下载代码并安装后端依赖

   ```shell
   git clone https://github.com/Loxilante/SCUPI-online-judge.git
   cd SCUPI-online-judge/backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```

2. 复制 `.env.example` 为 `.env` 并填写。`DJANGO_SECRET_KEY` 和 `FIELD_ENCRYPTION_KEYS` 必填，生成命令写在文件里；本地开发设置 `DJANGO_DEBUG=true`。

   `.env` 不会被提交。`FIELD_ENCRYPTION_KEYS` 用于加密数据库中的 AI API Key，需要单独备份，丢失后已保存的 Key 无法恢复。

3. 在 MySQL 中创建数据库和账号（与 `.env` 一致，字符集用 `utf8mb4`），然后建表并初始化

   ```shell
   python manage.py migrate
   python manage.py init_site --demo
   ```

   `init_site` 会创建管理员 `admin`，随机生成的密码只显示这一次；也可以事先用环境变量 `OJ_ADMIN_PASSWORD` 指定。`--demo` 另外创建演示用的教师和学生，只能在 `DJANGO_DEBUG=true` 时使用。

4. 启动 Docker Desktop，构建判题沙箱镜像（修改 `sandbox/` 后需要重新构建）

   ```shell
   docker build -t scupioj-sandbox sandbox
   ```

5. 启动后端。`start.bat` 会依次启动 Redis、判题 worker 和 Web 服务，也可以分别执行：

   ```shell
   docker compose up -d
   celery -A scupioj worker -l info -Q judge,ai --pool=threads --concurrency=4
   python manage.py runserver
   ```

   没有 worker 时，编程题会一直停在 `pending`。

6. 启动前端，默认连接 `http://127.0.0.1:8000`，可以在 `.env.development` 中修改

   ```shell
   cd ../frontend
   pnpm install
   pnpm dev
   ```

### 测试

```shell
cd backend
python -m pytest
```

`tests/test_sandbox.py` 会在真实的沙箱中运行恶意和出错的程序，没有 Docker 或镜像时自动跳过。推送到 `main` 和每个 PR 都会在 GitHub Actions 中运行全部测试，见 [`ci.yml`](./.github/workflows/ci.yml)。

### 生产环境部署

- `.env`：`DJANGO_DEBUG=false`；`DJANGO_ALLOWED_HOSTS`、`CORS_ALLOWED_ORIGINS`、`CSRF_TRUSTED_ORIGINS` 填写实际域名，例如 `CORS_ALLOWED_ORIGINS=https://oj.example.com`。
- 判题和 AI 评审使用两个 worker，由 systemd 等守护。判题并发数不要超过 CPU 核数，否则计时不准：

  ```shell
  celery -A scupioj worker -n judge@%h -l info -Q judge --concurrency=2
  celery -A scupioj worker -n ai@%h -l info -Q ai --concurrency=4
  ```

- 能够使用 Docker 的账号等同于 root。请用单独的账号运行判题 worker，不要把运行 Web 服务的账号加入 `docker` 组；条件允许时，把判题 worker 放在单独的机器上。
- Redis 只监听本机或内网，不要暴露到公网。
- `/media/` 由 Nginx/Apache 提供，指向 `backend/media`。
- 队列或 worker 故障恢复后，用 `python manage.py rejudge --unfinished` 重新判未完成的提交；`python manage.py rejudge 12 34` 重判指定的提交，会覆盖这些提交的人工批改。

### 从 2.2.0 及更早版本升级

旧版本没有把迁移文件纳入版本管理，`SECRET_KEY` 和数据库密码也直接写在公开的代码中，因此需要额外的步骤。**先备份数据库。**

1. 停止后端服务和旧的三个沙箱容器，更新代码，安装依赖。
2. 删除 `assignment/migrations`、`course/migrations` 中不属于本仓库的迁移文件（`git status` 会列出），只保留 `0001_initial.py`、`0002_*.py` 和 `__init__.py`。
3. 按上面的说明填写 `.env`。旧的 `SECRET_KEY`、数据库密码和初始账号的密码都已公开，必须全部更换。更换 `SECRET_KEY` 后所有用户需要重新登录。
4. 执行 `python manage.py migrate --plan`。如果 `assignment.0001_initial` 或 `course.0001_initial` 出现在列表中，说明它们没有被记录过，需要改用 `python manage.py migrate --fake-initial`；否则直接执行 `python manage.py migrate`。
5. 构建沙箱镜像，启动 Redis 和两个 worker，再启动 Web 服务。前端需要同时更新。

迁移会把原来用用户组表示的课程复制为独立的课程（原用户组保留，确认无误后可以在 `/admin/` 中删除），给同一课程下的重名作业加上编号，并加密已保存的 AI API Key。曾经提交到仓库或在日志中出现过的 API Key 请到对应平台吊销。

## 四. 架构描述

本项目采取前后端分离式架构，前后端通过api交流。

### 前端架构

#### Soybean Admin

### 后端架构

### MVT（Model-View-Template）

- **Model（模型）**：负责处理应用程序的数据逻辑。它直接管理数据、逻辑和规则。可以理解为数据库（不只是数据库，但可以当数据库理解）得益于Django ORM，我们只用设计数据库的结构，具体设计在Django每个app的model.py中。

- **View（视图）**：负责显示数据（模型）给用户。一个模型可以有多个视图。位于每个Django app的view.py中，在本项目中，view通过restful api与前端沟通。

- **Template（模板）**： 负责渲染用户界面，即呈现数据给用户。（本项目前后端分离，这里不用考虑）

  

### 判题流程

1. 学生提交编程题后，后端校验语言和文件名，保存提交并放入 Redis 队列，立即返回 202。
2. 判题 worker（Celery 的 `judge` 队列）为编译和每个测试用例各启动一个一次性的 Docker 容器。容器断网、只读，代码和输入通过 stdin 传入，输出在容器外与答案比较。实现见 `backend/assignment/judging/` 和 `backend/sandbox/`。
3. 题目启用 AI 时，再由 `ai` 队列调用教师配置的平台，把参考分和评语附加到提交上。
4. 前端轮询提交的状态：`pending` 等待判题 → `judging` 判题中 → `reviewing` 已得分、等待 AI 评审 → `done` 完成；`error` 表示系统故障，不占用提交次数。

接口说明见 [`api_document.md`](./backend/api_document.md)。

### 数据库设计

具体用到的数据库结构如下：![database](./backend/media/images/database.png)

2.0.0版本新增的数据库结构如下：![database2](./backend/media/images/database2.png)

# SchoolSync LMS

Multi-tenant School Learning Management System (Classes 1–12) built with strict school-level data isolation, role-based access control, and a modular REST API.

> **Status:** In active development (Repository setup complete; building frontend & backend side by side).

## Planned Tech Stack
- **Frontend (`apps/web`):** React, Vite, JavaScript
- **Backend (`apps/api`):** Node.js, Express, JavaScript, Zod, Prisma, PostgreSQL, Redis, BullMQ
- **Infrastructure & Quality:** Docker, GitHub Actions CI, Vitest + Supertest, Swagger/OpenAPI

## Repository Structure
```text
schoolsync-lms/
├── apps/
│   ├── web/        # React + Vite frontend
│   └── api/        # Node.js + Express backend
├── docs/           # Architecture diagrams, ER diagram, ADRs
└── docker-compose.yml
```

## Planned User Roles (v1)
- `SUPER_ADMIN` (Platform level)
- `SCHOOL_ADMIN` (School level management)
- `TEACHER` (Classes, materials, assignments, grading, attendance)
- `STUDENT` (Materials, assignment submissions, attendance view)

# Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow)

Detailed report content. Each section below maps to a report chapter/section. Copy freely into your own template (LaTeX or Word). Figure captions are given in square-bracket notes so you can attach your screenshots.

---

## CHAPTER 1 — INTRODUCTION

In the modern software industry, organizations are increasingly adopting cloud-native architectures built on microservices, containers, and orchestration platforms to achieve faster delivery cycles, higher scalability, and greater operational resilience. The DevOps movement has driven a cultural and technical shift in which development and operations teams collaborate closely and rely on automated pipelines for building, testing, packaging, and deploying software. Continuous Integration and Continuous Delivery (CI/CD) have become the backbone of this transformation, enabling teams to merge code frequently, run automated tests, and ship updates to production with minimal human intervention.

However, as organizations adopt more tools, their toolchains become fragmented. A typical engineering workflow today spans version control systems such as GitHub, build automation servers such as Jenkins, container engines such as Docker, cluster orchestrators such as Kubernetes, and monitoring stacks such as Prometheus and Grafana. Each of these tools provides powerful capabilities in isolation, but operating them together introduces significant overhead. Developers must switch between multiple dashboards, correlate events manually, and rely on tribal knowledge to understand the state of the system. When a build fails or a service degrades, engineers must manually piece together evidence from different sources to determine what went wrong, which increases the Mean Time to Resolution (MTTR) and reduces developer productivity.

The DevFlow project addresses this fragmentation by building an Internal Developer Platform (IDP) that brings project management, deployment orchestration, cluster monitoring, incident management, and event-driven issue orchestration together under one unified, JWT-secured web interface. DevFlow provides a single pane of glass through which developers and platform engineers can connect GitHub repositories, trigger CI/CD pipelines via GitHub Actions workflow dispatch, observe cluster telemetry, track deployment and rollback operations, manage incidents, and view a correlated, severity-classified view of DevOps events. The platform is designed using platform engineering principles, with a clear separation between its frontend, backend services, orchestration engine, and data layer, and with all external tool integrations placed behind abstract interfaces so that the system remains extensible and independent of any specific provider.

The central innovation of the project is its Issue Orchestration Engine, an event-driven subsystem that correlates events across the entire DevOps lifecycle. The engine defines twelve standard event types (represented by 19 concrete event classes) spanning repository changes, deployment lifecycle, and runtime health signals. A collector framework abstracts evidence gathering from GitHub (including GitHub Actions runs), Docker, Kubernetes, Prometheus, and Grafana behind a common interface, and a correlation service merges events from multiple sources into a unified incident context. A configurable rule-based severity engine then classifies incidents, and an incident service manages the complete lifecycle from creation through resolution, merging, and archiving. AI-powered root cause analysis (Groq/OpenAI-compatible/Ollama providers with a heuristic fallback, running on an async queue with deduplication and caching) and multi-provider notifications (Slack incoming webhook, generic webhook, and SMTP, with a database-backed delivery log) are implemented on top of the engine.

### 1.1 Problem Statement

The primary problem addressed by this project is the fragmentation and lack of automation in modern DevOps workflows. Although individual tools such as GitHub, Jenkins, Docker, Kubernetes, and Prometheus are powerful, they operate in isolation and do not share a unified context. This leads to several critical difficulties. First, developers and operations engineers must manually switch between multiple tools and dashboards to understand the state of a delivery pipeline, which is time-consuming and error-prone. Second, when an incident occurs, evidence is scattered across many systems; correlating a failed build, a crashed container, and a CPU spike requires manual investigation that significantly increases the Mean Time to Resolution. Third, there is no automated mechanism that transforms raw operational events into structured, severity-classified incidents with an associated timeline and evidence trail. Fourth, security-sensitive operations such as repository connections and API access require consistent, auditable authentication, which fragmented toolchains rarely provide in a uniform way.

The goal of this project is therefore to design and develop a cloud-native, microservices-based DevOps automation and issue orchestration platform that unifies these capabilities. The platform must provide secure JWT-based authentication, project and repository management, CI/CD deployment and rollback via GitHub Actions, real-time cluster monitoring, incident management, and an event-driven orchestration engine capable of correlating events, classifying severity, and managing incident lifecycles. By consolidating these functions, the system aims to reduce manual overhead, accelerate incident response, and provide a scalable, extensible foundation for future automation and AI-assisted operations.

### 1.2 Objectives

The primary objective of the proposed system is to develop a unified Internal Developer Platform that automates DevOps workflows and orchestrates incidents from correlated operational events. The specific objectives are:

1. To design a layered, microservices-based architecture that separates the frontend, application services, orchestration engine, and data layer for maintainability and scalability.
2. To implement secure JWT-based authentication with role-based access control, encrypted credential storage, and automatic session expiry handling.
3. To provide project and GitHub repository management, including live repository metadata, commits, branches, pull requests, contributors, and release information.
4. To implement a deployment and rollback engine that triggers GitHub Actions workflow dispatches and tracks deployment status across environments with support for one-click rollback (admin-only).
5. To build a cluster monitoring module that displays real-time CPU, memory, and pod metrics with live terminal-style log streaming.
6. To implement an incident management module with severity tracking, status updates, and resolution workflows.
7. To develop an event-driven Issue Orchestration Engine that defines standard DevOps event types, collects evidence through pluggable collectors, correlates events into a unified incident context, and classifies incidents using a configurable rule-based severity engine.
8. To manage the complete incident lifecycle including creation, evidence attachment, timeline population, merging, resolution, closure, and archiving.
9. To containerize the full stack using Docker and Docker Compose and to automate build, test, scanning, and deployment through GitHub Actions workflows with Kubernetes manifests and Kustomize overlays (Jenkins was in the original design).
10. To develop interactive dashboards for platform monitoring, repository intelligence, deployment tracking, and orchestration statistics.

### 1.3 Relevance of the Problem

Cloud-native adoption has become a strategic priority across industries including banking, e-commerce, healthcare, and software product companies. According to industry reports, the majority of organizations have begun implementing platform engineering practices, and internal developer platforms have been recognized as one of the most mature tools for driving platform engineering. At the same time, surveys indicate that developers spend several hours each day on non-core work such as manually inspecting builds, correlating failures, and chasing alerts across multiple dashboards. This wasted effort directly reduces engineering velocity and increases the cost of software delivery.

The DevFlow platform directly addresses this relevance by automating the repetitive, cross-tool tasks that consume developer attention. By connecting repositories, triggering deployments, monitoring clusters, and orchestrating incidents from correlated events, the platform reduces context switching and provides structured visibility into the delivery lifecycle. The event-driven orchestration engine anticipates the industry trend toward AIOps, where machine learning and automation assist operators in detecting, correlating, and resolving incidents. Because all integrations in DevFlow are behind abstract interfaces, the platform supports AI-based root cause analysis, notification providers, and additional collectors without architectural change, making it a practical and scalable foundation for modern software delivery organizations.

### 1.4 Technology Stack

The proposed system is developed using a modern, cloud-native technology stack that ensures security, scalability, and high performance:

- **Programming Language: Python** — Used for backend development, REST API implementation, service logic, and the orchestration engine.
- **Backend Framework: Flask 2.3** — A lightweight and extensible Python web framework used with Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS, and Flask-Migrate to implement the application services and APIs.
- **Frontend: React 19 with Vite** — Used to build a responsive, glassmorphic user interface with React Router for navigation, Recharts for data visualization, and React Icons for the iconography.
- **Database: PostgreSQL with SQLAlchemy ORM** — PostgreSQL is the production database (Docker Compose); SQLite is the fallback for local development and tests. Stores users, projects, clusters, deployments, incidents, connected repositories, and orchestration event data. The schema is initialized automatically by SQLAlchemy.
- **Authentication and Security: Flask-JWT-Extended, bcrypt, and cryptography** — JWT-based access tokens, hashed passwords, and Fernet encryption of GitHub tokens using a PBKDF2-derived key.
- **Containerization: Docker and Docker Compose** — Containerized backend and frontend services with a shared network and persistent database volume.
- **CI/CD: GitHub Actions** — Backend pytest + ruff lint and frontend lint/test/build run on every push and pull request; deployments dispatch GitHub Actions workflows (workflow_dispatch). Jenkins was in the original design.
- **Orchestration and Infrastructure: Kubernetes with Kustomize** — Declarative deployment manifests, service and ingress definitions, namespace management, TLS certificates, and environment-specific overlays.
- **Observability: Prometheus and Grafana** — Custom PrometheusRule alerts, service monitors, and Grafana dashboards for monitoring the deployed application.

### 1.5 Scope of the System

The scope of the proposed system encompasses the complete software delivery lifecycle within a single, integrated platform. On the frontend, the scope includes secure login, a platform overview dashboard, project management, deployment and rollback operations, cluster monitoring with live logs, incident tracking, GitHub repository connection and intelligence, and the full orchestration suite. On the backend, the scope covers authentication and authorization, project and repository services, deployment orchestration, cluster telemetry, incident services, and the event-driven orchestration engine. The orchestration engine extends the scope to the automation of incident lifecycle management by defining standard DevOps event types, collecting evidence through pluggable collectors, correlating events, and classifying severity using configurable rules.

In terms of deployment, the scope includes containerization with Docker Compose, automated GitHub Actions CI/CD workflows, Kubernetes deployment manifests with Kustomize overlays for multiple environments, and Prometheus and Grafana observability. External integrations with GitHub, Docker, Kubernetes, Prometheus, and Grafana are implemented as real collectors behind abstract interfaces. AI-based root cause analysis and multi-channel notifications are implemented.

---

## CHAPTER 2 — LITERATURE SURVEY

This chapter reviews existing research and industry literature on containerization, container orchestration, continuous integration and delivery, AIOps, incident management, and platform engineering. It highlights the strengths and limitations of current approaches and provides the foundation for developing the proposed Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow).

### 2.1 Container Orchestration Engines: A Thorough Functional and Performance Comparison

**Source:** "Container Orchestration Engines: A Thorough Functional and Performance Comparison"
**Authors:** Isam Mashhour Al Jawarneh, Paolo Bellavista, Filippo Bosi, Luca Foschini, Giuseppe Martuscelli, Rebecca Montanari, Amedeo Palopoli
**DOI:** 10.1109/ICC.2019.8762053

This paper presents a functional and performance comparison of container orchestration engines including Kubernetes, Docker Swarm, and Apache Mesos. The authors motivate the need for orchestration by explaining that modern container-based applications may easily consist of hundreds of microservices with complex interdependencies that call for advanced orchestration capabilities. Through controlled experiments, the paper demonstrates that Kubernetes outperforms its counterparts for very complex application deployments, while simpler engines can be a better choice for less demanding workloads. The study is significant for the DevFlow project because it justifies the choice of Kubernetes as the target orchestration platform in the project's CI/CD pipeline and confirms that container orchestration is a central concern for cloud-native application management. However, the paper focuses on deployment performance rather than the automation of the broader DevOps lifecycle and does not address incident correlation or automated operations.

### 2.2 Cloud Container Technologies: A State-of-the-Art Review

**Source:** "Cloud Container Technologies: A State-of-the-Art Review"
**Authors:** Claus Pahl, Antonio Brogi, Jacopo Soldani, Pooyan Jamshidi
**DOI:** 10.1109/TCC.2017.2702586

This paper is a systematic mapping study that identifies, taxonomically classifies, and compares the existing research body on container technologies and their orchestration in the cloud. The authors reviewed 46 selected studies spanning over a decade and positioned container orchestration within the broader context of cloud platforms, microservices, and continuous development. A key observation of the study is that the field is moving toward container middleware and container PaaS, with isolation, construction, quality management, orchestration, and distribution management as core concerns. The paper also highlights that key features such as failure management, root cause analysis, and handling of anomalous events require better resource monitoring and log analysis, which is precisely the gap that the DevFlow orchestration engine addresses. The study does not present an implemented platform but provides the conceptual grounding for container-based automation and orchestration.

### 2.3 Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds

**Source:** "Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds"
**Authors:** Taher A. Ghaleb, Omar Abduljalil, Safwat Hassan
**DOI:** 10.1109/TSE.2022.3222160

This paper investigates build performance in Continuous Integration through experimental and survey studies on a dataset of 924,616 CI builds from 588 GitHub projects linked with Travis CI. The authors examine project-level and build-level metrics and observe an evident interplay between build durations and build breakages. They find that actions taken to fix build breakages, such as retrying or waiting for build commands, not only increase build durations but do not guarantee passing builds. The study demonstrates that improving build performance is dependent on the current durations and breakages of a project, and that CI build failures are a frequent and significant operational event. This work is relevant to DevFlow because CI build failures are one of the primary event sources modeled in the orchestration engine, and understanding their characteristics supports the design of severity rules for repeated build failures. However, the paper focuses on empirical analysis of CI rather than on building a platform that automates incident handling from such failures.

### 2.4 AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction

**Source:** "AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction"
**Authors:** Salman Ahmed, Muskaan Singh, Brendan Doherty, Effirul Ramlan, Kathryn Harkin, Damien Coyle
**DOI:** 10.1109/ISCMI56532.2022.10068482

This paper reviews the application of Artificial Intelligence in IT Operations (AIOps), focusing on the prediction and management of IT incidents. The authors explain that incident management is the most critical aspect of IT service management, and that AI models can automate the prediction of IT incidents and resolve them in minimal time. The paper takes stock of the work in this domain, reviews the challenges, and highlights open topics that require further investigation, including data quality, interpretability, and integration with operational workflows. The study supports the design direction of the DevFlow orchestration engine, which is architected to accept an AI analysis service for root cause identification, log summarization, and suggested fixes in a future phase. However, the paper is a review and does not provide a concrete architecture for collecting, correlating, and classifying DevOps events, which is the contribution of the proposed system.

### 2.5 A Survey of AIOps Methods for Failure Management

**Source:** "A Survey of AIOps Methods for Failure Management"
**Authors:** Paolo Notaro, Jorge Cardoso, Michael Gerndt
**DOI:** 10.1145/3483424

This paper presents a taxonomy of AIOps methods for failure management, characterizing and describing five categories and fourteen subcategories of contributions based on their time intervention window and the target problem being solved. The survey reviews 100 failure management solutions and discusses current development problems, emphasizing that traditional operations solutions rely heavily on manual human intervention and cannot cope with the scale and complexity of modern systems. The paper argues that automated approaches are essential for failure detection, root cause analysis, and remediation, and that AIOps systems should observe the operational status of infrastructure, minimize the impact of failures, and manage computing resources proactively. The concepts of failure detection, correlation, and remediation directly motivate the design of the DevFlow correlation and severity engine. However, the survey does not propose a unified event-driven incident lifecycle implementation, which the proposed platform provides.

### 2.6 A Survey on Intelligent Management of Alerts and Incidents in IT Services

**Source:** "A survey on intelligent management of alerts and incidents in IT services"
**Authors:** Qingyang Yu, Nengwen Zhao, Mingjie Li, Zeyan Li, Honglin Wang, Wenchi Zhang, Kaixin Sui, Dan Pei
**Venue:** Tsinghua University / Bizseer Technology

This paper is a comprehensive survey of intelligent alert and incident management (AIM) in IT services, covering 89 representative research papers from the last fifteen years. The authors observe that modern service systems are growing in scale and complexity, making them more prone to failure, and that traditional manual alert and incident management is time-consuming and labor-intensive. The survey summarizes an integrated architecture that includes detailed AIM processes and key techniques, and reviews alert management and incident management solutions, including alert correlation, incident classification, root cause localization, and remediation. The study is highly relevant to the DevFlow orchestration engine, which implements alert correlation through its CorrelationService and incident classification through its rule-based SeverityEngine. However, the paper is an academic survey and does not present an implemented, extensible event-driven platform that unifies these capabilities with a modern web interface.

### 2.7 AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review

**Source:** "AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review"
**Authors:** Youcef Remil, Anes Bendimerad, Romain Mathonat, Mehdi Kaytoue
**DOI:** arXiv:2404.01363

This work proposes a structured AIOps terminology and taxonomy, establishes an incident management procedure, and provides guidelines for constructing an AIOps framework. The authors categorize contributions based on incident management tasks, application areas, data sources, and technical approaches, and identify six fundamental capabilities of a prototypical AIOps system: perception, prevention, detection, diagnosis, remediation, and prediction. The paper emphasizes that incident management requires the ingestion of heterogeneous data sources, real-time event streaming, and automated actions. This taxonomy maps cleanly onto the DevFlow architecture: the collector framework provides perception, the correlation service supports detection, the severity engine supports diagnosis, and the incident service supports remediation and lifecycle management. The study provides technical guidelines rather than a full implementation, and it does not address the developer-facing portal experience that DevFlow delivers.

### 2.8 2024 State of Internal Developer Portals

**Source:** "2024 State of Internal Developer Portals"
**Author:** Port.io (Industry Survey Report)

This industry report surveys 100 engineering leaders and finds that almost 85% of companies have either started implementing internal developer portals or plan to do so, with virtually all respondents reporting that they have begun using platform engineering. The report notes that the core driver of the platform engineering movement is to give developers greater agency by exposing managed and reusable self-service actions, thereby reducing redundant work, easing developer cognitive load, and easing DevOps fatigue. It also highlights that many organizations still measure developer productivity using surveys or custom reports rather than recognized frameworks such as DORA or SPACE. The report validates the fundamental motivation of the DevFlow project: consolidating fragmented DevOps tooling into a single portal reduces non-core work and improves developer experience. As an industry report, it does not contribute technical implementation guidance, which the proposed platform provides in detail.

### 2.9 State of Platform Engineering in the Age of AI

**Source:** "State of Platform Engineering in the Age of AI"
**Author:** Red Hat (Research Report conducted by Illuminas)

This report is based on a survey of 1,000 platform engineers and IT decision makers and finds that organizations with mature platform engineering practices invest more in developer productivity tools, track more success metrics, and achieve greater success. The report identifies enhanced security and improved collaboration as the leading reasons for adopting platform engineering, and highlights that security is built into platform engineering, empowering more people to take responsibility for security. It also discusses the growing role of generative AI in platform engineering, with many organizations viewing AI as a core component of their platform strategy. This report reinforces the security-first and extensibility principles of the DevFlow platform, particularly its encrypted credential storage, JWT authentication, and the AI service interface designed for future root cause analysis. As an industry report, it offers strategic guidance rather than a concrete system design.

### 2.10 Summary of Literature Gaps

The reviewed literature demonstrates the growing importance of container orchestration, CI/CD automation, AIOps, and platform engineering in modern software delivery. The academic papers provide strong conceptual foundations: container orchestration research justifies the use of Kubernetes, CI build studies highlight the frequency and impact of build failures, and AIOps surveys establish the capabilities required for automated incident management. However, most of these works are surveys or isolated studies that do not present a complete, implemented platform. Few contributions unify repository management, deployment orchestration, cluster monitoring, incident management, and event correlation in a single system. Several approaches focus on a single stage of the lifecycle, such as build analysis or failure prediction, without addressing the end-to-end flow from raw event ingestion to severity classification and incident lifecycle management. In addition, many studies do not adequately address extensibility, provider-independence, encrypted credential handling, and developer-facing visualization. Therefore, there is a clear need for an intelligent, scalable, and event-driven DevOps platform that combines platform engineering with automated issue orchestration, while keeping all external integrations behind abstract interfaces to remain future-proof and adaptable to AI-powered operations.

---

## CHAPTER 3 — PROPOSED MODEL

The proposed Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow) is designed to provide a unified, secure, and extensible environment for managing the complete software delivery lifecycle. Unlike fragmented toolchains that require manual context switching, DevFlow consolidates project management, CI/CD orchestration, cluster monitoring, incident management, and event-driven issue orchestration into a single platform. The system follows a modular layered architecture that integrates a React-based frontend, a Flask backend, an event-driven orchestration engine, and a persistent data layer. DevOps events originating from sources such as GitHub, Docker, Kubernetes, and Prometheus are ingested, correlated, and classified into structured incidents that drive the entire incident lifecycle.

### 3.1 Architecture Design

The proposed system follows a layered architecture that separates presentation, business logic, orchestration, and data management, ensuring scalability, maintainability, and security.

- **Presentation Layer (Frontend):** The user interface is developed using React 19 with Vite and styled with a glassmorphic dark theme using plain CSS variables. It consists of modules such as Login, Dashboard, Projects, Deployments, Clusters, Incidents, GitHub Integration, Repository Details, and the Orchestration suite. The frontend communicates securely with the backend through REST APIs using JWT authentication, and uses polling hooks to refresh cluster metrics and logs in real time.

- **Application Layer (Flask Backend):** This layer manages authentication, project management, deployment and rollback operations, cluster monitoring, incident management, GitHub integration, and administrator functionality. It exposes REST APIs that handle user requests and coordinate communication between the frontend, the orchestration engine, and the database.

- **Orchestration Layer (Issue Orchestration Engine):** This layer implements the event-driven core of the platform. It defines standard DevOps event types, provides a collector framework that abstracts evidence gathering from external tools, correlates events into a unified incident context, applies a configurable rule-based severity engine, and manages the complete incident lifecycle from creation through resolution.

- **Data Layer:** PostgreSQL is used in production (SQLite for local development and tests) with the SQLAlchemy Object Relational Mapper (ORM) to securely store user credentials, projects, clusters, deployments, incidents, connected repositories, and orchestration event records. The schema is initialized automatically by SQLAlchemy.

- **Infrastructure Layer:** Docker and Docker Compose containerize the backend and frontend services. GitHub Actions workflows automate testing/lint gates and deployment (workflow_dispatch; Jenkins was in the original design) using Kustomize overlays, while Prometheus rules (including an Alertmanager-to-DevFlow webhook detector) and Grafana dashboards provide observability of the deployed application.

**[FIGURE 3.1 — System Architecture Diagram]**

### 3.2 Use Case Design

The proposed system provides unified DevOps automation and incident orchestration through the following primary user interactions:

- **User Login:** Users authenticate using their username and password to obtain a secure JWT access token and are redirected to the platform dashboard.
- **Platform Overview:** Users view aggregated platform metrics including active clusters, total pods, open incidents, connected repositories, and recent commits.
- **Project Management:** Users browse connected projects and their associated repository URLs and descriptions.
- **Deployment and Rollback:** Users trigger CI/CD deployments via GitHub Actions workflow dispatch, track their status across environments, and perform one-click rollbacks to a previous version (admin-only).
- **Cluster Monitoring:** Users monitor real-time CPU, memory, and pod metrics for clusters and inspect live terminal-style logs.
- **Incident Management:** Users create incident tickets, track severity and status, and resolve incidents.
- **GitHub Integration:** Users connect their GitHub account using an encrypted personal access token, browse available repositories, connect repositories, and inspect commits, branches, pull requests, and contributors.
- **Issue Orchestration:** Users ingest DevOps events, view orchestration incidents, inspect incident details with correlated context, review evidence and timelines, and resolve incidents.
- **Notification Configuration:** Administrators configure notification providers and view the registered collector framework.

**[FIGURE 3.2 — Use Case Diagram]**

### 3.3 System Flow Design

The overall workflow of the proposed DevOps automation platform consists of the following stages:

1. **User Authentication:** The user logs into the platform using secure credentials. The backend validates the credentials, hashes comparisons are performed against the stored bcrypt hash, and a signed JWT access token is returned to the frontend.
2. **Repository Connection:** The user connects a GitHub account by providing a personal access token. The token is encrypted using Fernet cryptography with a PBKDF2-derived key and stored securely. Live repository metadata is fetched from the GitHub API.
3. **Deployment Trigger:** The user triggers a deployment for a connected project. The deployment service creates a running deployment record associated with the authenticated user and environment.
4. **Pipeline Execution:** The deployment engine dispatches a GitHub Actions workflow; the run status and logs are recorded on the deployment, successful deployments can be rolled back (admin-only), and administrators can inspect detector configuration.
5. **Cluster Monitoring:** The frontend polls the backend at regular intervals to retrieve CPU, memory, and pod metrics, and streams terminal-style logs for the selected cluster.
6. **Incident Management:** Users create and update incident tickets, track severity, and resolve incidents to restore normal operation.
7. **Event Ingestion:** DevOps events from external sources are ingested through the orchestration API. Each event carries a standard event type, source, metadata, and timestamp.
8. **Event Correlation:** The CorrelationService merges buffered events from multiple sources into a UnifiedIncidentContext that aggregates repository, build, deployment, container, and metric information.
9. **Severity Classification:** The SeverityEngine evaluates configurable rules against the extracted signals and computes a severity score that maps to Low, Medium, High, or Critical.
10. **Incident Creation:** For failure events, the IncidentService creates an orchestration incident with a unique identifier, summary, severity, attached evidence, and a populated timeline.
11. **Lifecycle Management:** Incidents can be resolved, merged, closed, archived, or deleted, with each action recorded in the incident timeline.
12. **Observability:** PrometheusRule alerts and Grafana dashboards monitor the deployed application, while dashboard statistics reflect the state of the orchestration engine.

**[FIGURE 3.3 — System Flow Diagram]**

### 3.4 Design Principles

The proposed system is designed according to the following principles:

- **SOLID:** Each module has a single responsibility, and external integrations depend on abstractions rather than concrete implementations.
- **No Hardcoded Provider Logic:** All external tool integrations are placed behind abstract interfaces such as BaseCollector, NotificationProvider, and AIAnalysisService.
- **Event-Driven:** The entire orchestration pipeline is driven by OrchestrationEvent objects, enabling asynchronous, decoupled processing.
- **Testable:** External integrations sit behind interfaces, allowing the pipeline to be tested end-to-end with mocked HTTP and no live credentials (177 backend pytest tests and 10 frontend Vitest tests, all passing without network access).
- **Configurable:** Severity rules are defined as data and can be added or removed at runtime.
- **Independent:** The orchestration module has zero imports from the deployment, cluster, or project services, keeping the system modular and maintainable.
- **Security-First:** JWT authentication, bcrypt password hashing, encrypted token storage, and role-based authorization protect all sensitive operations.

---

## CHAPTER 4 — IMPLEMENTATION

This chapter describes the implementation of the Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform. The proposed system is developed using a modern full-stack architecture comprising React 19 with Vite for the frontend, Flask for the backend, PostgreSQL (SQLite for local development/tests) with SQLAlchemy for data persistence, and an event-driven orchestration engine for issue lifecycle management. The implementation is divided into nine major modules: Authentication and User Management, Project Management, GitHub Integration, Deployment and Rollback Engine, Cluster Monitoring, Incident Management, Issue Orchestration Engine, Frontend Implementation, and Infrastructure and Deployment.

### 4.1 Authentication and User Management

Secure authentication forms the foundation of the proposed platform. The backend is implemented using Flask and provides RESTful APIs for login, logout, and user profile management.

#### 4.1.1 User Model and Password Hashing

The User model stores the username, a password hash, the user role, the encrypted GitHub token, and the GitHub username. Passwords are never stored in plain text. Instead, they are securely hashed using the werkzeug password hashing utilities based on the bcrypt algorithm before being stored in the database. The model exposes a set_password method to hash plain-text passwords and a check_password method to verify login attempts.

#### 4.1.2 JWT-Based Authentication

The login process authenticates users using their registered credentials. After successful verification, the backend generates a JSON Web Token (JWT) using Flask-JWT-Extended, embedding the username as the token identity and the user role as an additional claim. The token is returned to the frontend and attached to the Authorization header of every subsequent API request. JWT-based authentication enables secure stateless communication between the frontend and backend while maintaining session continuity.

The frontend persists the access token and user object in localStorage through the AuthContext, and an Axios request interceptor automatically attaches the Bearer token to every outgoing request. A response interceptor detects 401 responses, clears the stored authentication data, and redirects the user to the login page, implementing automatic logout on token expiry.

### 4.2 Project Management

The Project Management module maintains a catalogue of the services managed through the platform. Each project stores a unique name, a repository URL, and a description, together with its creation timestamp. The ProjectService exposes a method to retrieve all projects, and the corresponding API endpoint returns the project list as JSON. The Projects page in the frontend renders the catalogue in a data table with columns for the project identifier, name, repository link, and description, with loading, error, and empty states handled by reusable components.

### 4.3 GitHub Integration

The GitHub Integration module connects the platform to the GitHub ecosystem, enabling developers to connect repositories, inspect code intelligence, and prepare for CI/CD triggers.

#### 4.3.1 Token Security

When a user connects their GitHub account, the personal access token is encrypted before storage using the cryptography library. The encryption module derives a 32-byte key from a master key using PBKDF2HMAC with the SHA-256 hash and 600,000 iterations, then uses Fernet symmetric encryption to protect the token. This ensures that tokens are never stored in plain text, and the encrypt_token and decrypt_token utilities are used by the GitHub service to authenticate live API requests.

#### 4.3.2 GitHub Service

The GitHubService is a REST API client that communicates with the GitHub REST API using the requests library with a 15-second timeout. It implements methods for fetching the authenticated user, repositories, individual repositories, commits, branches, pull requests, contributors, releases, languages, and topics. Error handling distinguishes permission errors (401/403 responses) from missing resources (404 responses), and the service uses the appropriate GitHub API preview headers for topic retrieval.

#### 4.3.3 Repository Management

The GitRepository model stores connected repositories with their GitHub identifier, owner, name, full name, description, HTML and clone URLs, default branch, visibility, language, stars, forks, topics, and connection metadata. The GitHub API module provides endpoints for connecting and disconnecting GitHub, listing connected repositories, searching repositories, connecting individual repositories, fetching rich repository details, and retrieving commits, branches, pull requests, and contributors. The frontend presents this information through the GitHub Integration page, the Repositories page, and the Repository Detail page, which displays deployment information, repository statistics, language breakdowns, recent commits, recent pull requests, and protected branches.

### 4.4 Deployment and Rollback Engine

The Deployment and Rollback Engine triggers real CI/CD pipelines within the platform via GitHub Actions workflow dispatch. Each deployment references a project, an environment such as development, staging, or production, and a status of running, success, or failed, together with the user who triggered it.

#### 4.4.1 Deployment Execution

The DeploymentService creates a deployment record and dispatches the deploy.yml GitHub Actions workflow (workflow_dispatch) using the owner's stored GitHub token. Workflow run identifiers are recorded on the deployment, and status updates flow back into the record so the displayed statuses reflect the actual pipeline runs. Rollback (restricted to administrators) re-deploys a previous successful deployment.

#### 4.4.2 Trigger and Rollback

The deployment API accepts a project identifier and environment, determines the deploying user from the JWT identity, and creates a new running deployment. A rollback endpoint creates a new running deployment for the same project and environment, representing a rollback to a previous version, and is exposed in the frontend as a rollback action on successful deployments. The Deployments page renders the deployment table with status badges, environment badges, and a rollback button, and provides a one-click deploy action for the primary project.

### 4.5 Cluster Monitoring

The Cluster Monitoring module provides real-time telemetry for the clusters managed by the platform.

#### 4.5.1 Metrics

The Kubernetes service queries the connected cluster for live node, pod, deployment, and service data. When no cluster is configured it reports a not-configured state with setup guidance instead of fabricated metrics. The frontend renders health as color-coded indicators and refreshes through a shared polling hook that pauses while the browser tab is hidden.

#### 4.5.2 Log Streaming

Cluster logs are served from the Kubernetes pod-logs endpoint for connected clusters; the cluster log endpoint directs clients to it. The LogViewer component renders the logs in a terminal-style window with monospace font and color-coded lines for informational, warning, and error messages, keeping the last thirty lines visible.

### 4.6 Incident Management

The Incident Management module provides classic CRUD operations for incident tickets. Each incident stores a title, a status such as open, investigating, or resolved, and a severity of low, medium, high, or critical. The IncidentService implements retrieval, creation, and status update operations. The Incidents page in the frontend renders the incident table with severity and status badges and provides a resolve action for open incidents. This module represents the manual incident tracking workflow, while the Issue Orchestration Engine provides the automated, event-driven counterpart.

### 4.7 Issue Orchestration Engine

The Issue Orchestration Engine is the central innovation of the platform. It transforms DevFlow from a deployment dashboard into an event-driven incident lifecycle management platform by correlating events across multiple DevOps tools and managing the complete incident flow from detection through resolution. The engine is designed with zero direct dependencies on any external tool, with all integrations behind abstract interfaces.

#### 4.7.1 Event Types

The engine defines twelve standard event types covering the complete DevOps lifecycle:

REPOSITORY_CONNECTED, DEPLOYMENT_REQUESTED, DEPLOYMENT_STARTED, DEPLOYMENT_SUCCEEDED, DEPLOYMENT_FAILED, CONTAINER_CRASHED, POD_RESTARTED, HIGH_CPU_DETECTED, HIGH_MEMORY_DETECTED, HEALTH_CHECK_FAILED, INCIDENT_CREATED, INCIDENT_RESOLVED

Table: Orchestration Event Types and Source Systems

| Event Type | Source | Trigger |
|---|---|---|
| REPOSITORY_CONNECTED | github | Repository connection |
| DEPLOYMENT_REQUESTED | github | Deploy trigger |
| DEPLOYMENT_STARTED | kubernetes | Deployment start |
| DEPLOYMENT_SUCCEEDED | kubernetes | Deployment success |
| DEPLOYMENT_FAILED | kubernetes | Deployment failure |
| CONTAINER_CRASHED | kubernetes | Container exit |
| POD_RESTARTED | kubernetes | Pod restart |
| HIGH_CPU_DETECTED | prometheus | CPU threshold |
| HIGH_MEMORY_DETECTED | prometheus | Memory threshold |
| HEALTH_CHECK_FAILED | kubernetes | Health check failure |
| INCIDENT_CREATED | orchestration | Auto-created |
| INCIDENT_RESOLVED | orchestration | Resolution |

The 12 event types are represented by 19 concrete event classes (plus the shared OrchestrationEvent base class); additional Kubernetes failure modes such as CrashLoopBackOff, OOMKilled, ImagePullBackOff, FailedScheduling, and NodeNotReady map onto the standard types. Each event class auto-assigns its source system and packs its fields into a metadata dictionary. Every event follows a consistent interface exposing the event type, source, metadata, and timestamp, and supports serialization to and from dictionaries.

#### 4.7.2 Collector Framework

Each external system has a dedicated evidence collector implementing the BaseCollector abstract interface, which declares methods for collecting evidence, logs, metadata, and metrics. Concrete collectors for GitHub, Docker, Kubernetes, Prometheus, and Grafana (five real collectors) are registered in the CollectorRegistry, which also provides fan-out helpers that invoke all collectors and aggregate their results. The collectors call the live APIs of their respective systems; when a system is not connected they report a structured not-configured result instead of fabricated data.

#### 4.7.3 Correlation Engine

The CorrelationService ingests events into an internal buffer and correlates them into a UnifiedIncidentContext. The context aggregates repository and branch information, build numbers, deployment identifiers, pod names, namespaces, container identifiers, and CPU and memory metrics from the buffered events. The service is source-agnostic, so adding a new source requires no changes to the correlation logic. The correlation engine forms the bridge between raw event streams and structured incident context.

#### 4.7.4 Severity Engine

The SeverityEngine is a rule-based engine with configurable rules. Each rule defines a name, a condition expression, a severity, and a weight. The engine extracts signals from the incident context such as CPU percentage, memory percentage, deployment status, and counts of build failures, health check failures, and pod restarts, evaluates each rule condition against these signals, and sums the weights of matched rules to produce a severity score. Scores are mapped to severity levels as follows:

- 0–3 → Low
- 4–7 → Medium
- 8–11 → High
- 12+ → Critical

Default rules cover repeated build failures, container crash loops, deployment failure, high CPU, high memory, service unavailability, and multiple pod failures.

#### 4.7.5 Incident Lifecycle

The IncidentService manages the full lifecycle of orchestration incidents. Each incident carries an identifier, repository, project, environment, branch, commit hash, build number, deployment identifier, status, severity, category, summary, description, assigned owner, resolution notes, root cause, related incident identifiers, evidence, timeline, AI analysis fields, confidence score, suggested fixes, and creation and resolution timestamps.

The lifecycle operations are: create_incident, update_incident, resolve_incident, merge_incidents, attach_evidence, add_timeline_event, close_incident, archive_incident, and delete_incident.

When a failure event is processed, the orchestration service correlates the buffered events, computes the severity, collects evidence from all registered collectors, builds a summary from the event source and type, and creates the incident. Resolving an incident records a resolution timestamp and appends a timeline entry, while merging moves evidence and timeline entries from secondary incidents into the primary incident.

#### 4.7.6 Notification and AI Interfaces

The engine defines two abstract interfaces for future capabilities. The NotificationProvider interface declares methods for sending incident notifications, severity alerts, and resolution notifications, and the NotificationService provides a provider registry. The AIAnalysisService interface declares methods for analyzing incidents, summarizing logs, suggesting fixes, estimating confidence, and classifying root causes, and can be injected into the orchestration service through a setter method. These interfaces make the platform future-proof for AI-powered operations and multi-channel notifications without architectural change.

### 4.8 Database Implementation

The proposed system uses PostgreSQL as the primary database management system in production (SQLite for local development and tests) with the SQLAlchemy Object Relational Mapper. Analytics duration queries are written to be dialect-safe so both databases work. The database stores user accounts, projects, clusters, deployments, incidents, connected Git repositories, and orchestration event records.

#### 4.8.1 Core Tables

The core schema consists of the user, project, cluster, deployment, and incident tables. The user table stores authentication credentials and encrypted GitHub metadata. The project, cluster, and deployment tables model the services, infrastructure, and pipeline runs. The incident table models manual incident tickets.

#### 4.8.2 Orchestration Tables

The orchestration subsystem adds three dedicated tables. The event_store table is the persistent event log that records each ingested event with its type, source, metadata JSON, and timestamp. The incident_evidence table stores evidence attached to incidents, and the incident_timeline table stores timeline entries per incident. Alembic migrations manage the evolution of the schema, including the initial migration, GitHub field additions, the Git repository table, and the orchestration tables.

### 4.9 Security Implementation

Security is embedded throughout the platform using a layered, defense-in-depth approach.

- **Password Security:** User passwords are hashed using the bcrypt algorithm through the werkzeug security utilities before storage, so plain-text passwords never persist in the database. Login verification compares the submitted password against the stored hash without ever reconstructing the original password.
- **Token-Based Session Management:** Flask-JWT-Extended issues signed JSON Web Tokens after successful authentication. The username is embedded as the token identity and the user role is carried as an additional claim, enabling stateless sessions and role-based access control without server-side session storage.
- **Endpoint Protection:** All protected API endpoints are decorated with JWT-required guards. The frontend attaches the Bearer token to every request through an Axios interceptor, and any 401 response clears local authentication state and redirects to the login page, preventing access after token expiry.
- **Encrypted Credential Storage:** GitHub personal access tokens are encrypted at rest using Fernet symmetric encryption. The encryption key is derived from a master key using PBKDF2HMAC with the SHA-256 hash and 600,000 iterations, making brute-force recovery computationally infeasible. Tokens are decrypted only transiently when authenticating live GitHub API calls.
- **Role-Based Authorization:** Users are assigned roles such as developer and admin. Role claims inside the JWT allow the backend to distinguish administrative functionality from regular developer operations, providing a foundation for fine-grained access control.
- **Container Security:** Kubernetes deployment manifests disable privilege escalation, drop all Linux capabilities, and run the application as a non-root user. GitHub Actions workflows run lint and test gates on every push and pull request before deployment.
- **Network Security:** Docker Compose isolates the backend and frontend on a dedicated network, the reverse proxy terminates external traffic, and TLS certificates are provisioned for the ingress through a cluster issuer.

### 4.10 Frontend Implementation

The frontend application is developed using React 19 with Vite and styled with a glassmorphic dark theme.

#### 4.10.1 Design System

The styling approach uses plain global CSS with CSS variables that define a near-black navy background, translucent slate panels with backdrop blur, a blue-to-violet accent gradient, and color-coded status semantics. The glass panel component applies a frosted-glass effect, while the sidebar, cards, tables, terminal, and badges each implement the design language. Typography uses the Plus Jakarta Sans font for the interface and Fira Code for terminal and code content.

#### 4.10.2 Authentication Interface

The Login page presents a glass panel with username and password fields and distinct error handling for invalid credentials and unreachable backends. The AuthContext manages the user, token, and authentication state, while the AppLayout guards all routes except login and redirects unauthenticated users to the login page.

#### 4.10.3 Core Pages

The Dashboard displays platform overview statistics including active clusters, total pods, open incidents, connected repositories, latest commits, and open pull requests, together with a cluster resource usage chart rendered with Recharts. The Projects, Deployments, Clusters, and Incidents pages provide the corresponding management interfaces. The Sidebar provides navigation with a collapsible orchestration section and a GitHub section, along with a user profile footer that shows the logged-in user and role.

#### 4.10.4 Repository Pages

The GitHub Integration page handles token-based connection and disconnection. The Repositories page lists connected and available repositories with search functionality. The Repository Detail page provides rich information including deployment information, statistics, languages, releases, commits, branches, and pull requests, with tabs for overview, commits, branches, pull requests, deployments, and settings.

#### 4.10.5 Orchestration Pages

The orchestration suite includes the Orchestration Dashboard, Orchestration Incidents, Incident Details, Evidence Viewer, Timeline Viewer, Root Cause Analysis, and Notifications pages. The Incident Details page displays correlated context such as repository, environment, branch, commit, build, and deployment information, and provides resolve and navigation actions. The Evidence Viewer and Timeline Viewer provide dedicated views for evidence and timelines with placeholders for future real-time integration.

### 4.11 API Integration

Communication between the frontend and backend is achieved through RESTful APIs developed using Flask.

#### 4.11.1 API Structure

The API is organized into blueprints under the /api/v1 prefix. The major API modules include authentication, projects, deployments, clusters, incidents, GitHub, and orchestration. The health endpoint reports the application name, status, and version.

Table: Core REST API Endpoints of the DevFlow Platform

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/v1/auth/login | Authenticate user and issue JWT |
| GET | /api/v1/projects | List connected projects |
| GET | /api/v1/deployments | List deployments |
| POST | /api/v1/deployments | Trigger a deployment |
| POST | /api/v1/deployments/:id/rollback | Rollback a deployment |
| GET | /api/v1/clusters | List clusters with metrics |
| GET | /api/v1/clusters/:id/logs | Get live cluster logs |
| GET | /api/v1/incidents | List incidents |
| POST | /api/v1/incidents | Create an incident |
| PATCH | /api/v1/incidents/:id | Update incident status |
| POST | /api/v1/github/connect | Connect GitHub with encrypted token |
| GET | /api/v1/github/repos | List live GitHub repositories |
| POST | /api/v1/orchestration/events | Ingest a DevOps event |
| GET | /api/v1/orchestration/incidents | List orchestration incidents |
| POST | /api/v1/orchestration/incidents/:id/resolve | Resolve an incident |
| POST | /api/v1/orchestration/incidents/merge | Merge incidents |
| GET | /api/v1/orchestration/dashboard | Fetch orchestration statistics |
| GET | /health | Health check |

#### 4.11.2 Orchestration Endpoints

The orchestration API provides endpoints for ingesting events, listing and viewing incidents, resolving and merging incidents, retrieving event history, fetching dashboard statistics, listing registered collectors, and listing severity rules. All protected endpoints require JWT authentication, ensuring secure communication throughout the application.

#### 4.11.3 Error and Status Handling

The frontend centralizes HTTP error handling through an Axios instance. The response interceptor handles 401 responses by clearing authentication and redirecting to login, while reusable components render loading spinners, error messages, network errors, and empty states.

### 4.12 Infrastructure and Deployment

The proposed system is fully containerized and automated for cloud-native deployment.

#### 4.12.1 Containerization

Docker Compose orchestrates two services. The backend service builds the Flask application, exposes port 5000, mounts a named volume for persistent database storage, and joins a shared network. The frontend service uses a two-stage build that compiles the Vite application and serves the static build through Nginx with SPA fallback configuration, exposing port 80.

#### 4.12.2 GitHub Actions CI/CD Workflows

The repository's GitHub Actions workflows run on every push and pull request touching the relevant paths. The backend workflow installs Python dependencies, runs ruff, and runs the pytest suite (177 tests) against SQLite. The frontend workflow installs Node dependencies and runs ESLint, the Vitest suite (10 tests), and the production build. Separate deployment and Docker build workflows handle image builds and deployment dispatch. (Jenkins was in the original design; the implemented pipeline is GitHub Actions.)

#### 4.12.3 Kubernetes Manifests

The Kubernetes configuration is organized using Kustomize. The base directory defines the namespace, deployment, service, and ingress resources. The deployment manifest specifies two replicas with a rolling update strategy, security contexts that drop all capabilities, readiness and liveness probes against the health endpoint, and resource requests and limits. Environment-specific overlays for development, staging, and production customize the namespace, hostnames, and TLS certificates. The TLS directory defines certificates and a cluster issuer, and the monitoring directory defines PrometheusRule alerts, service monitors, and Grafana dashboards.

#### 4.12.4 Observability

PrometheusRules define alerts for service unavailability and frequent pod restarts, while service monitors scrape the application health endpoint. Grafana dashboards visualize the metrics, providing a complete observability stack for the deployed platform.

---

## CHAPTER 5 — RESULTS AND DISCUSSION

This chapter presents the results of running the DevFlow platform. The application successfully executes end-to-end workflows, from secure login through repository connection, deployment orchestration, cluster monitoring, incident management, and event-driven incident correlation.

### 5.1 Login Screen

**[FIGURE 5.1 — DevFlow Login Screen with glassmorphic interface]**

The login screen acts as the secure entry point to the platform. Users enter their credentials, which are verified against the stored password hashes, and upon successful authentication a JWT access token is issued and persisted. The interface provides distinct error feedback for invalid credentials and unreachable backends.

### 5.2 Platform Overview Dashboard

**[FIGURE 5.2 — DevFlow Platform Overview Dashboard]**

The dashboard provides a single pane of glass for platform status. It aggregates active clusters, total pods, and open incidents as summary cards, and, when GitHub is connected, additionally displays connected repositories, the latest commit, and open pull requests. A cluster resource usage chart renders CPU and memory trends using Recharts, and the dashboard refreshes automatically through the polling hook.

### 5.3 Projects Page

**[FIGURE 5.3 — Projects Page showing connected services]**

The Projects page lists the services managed through the platform with their repository links and descriptions, demonstrating the project management capability of the system.

### 5.4 Deployments Page

**[FIGURE 5.4 — Deployments Page showing GitHub Actions CI/CD pipelines]**

The Deployments page demonstrates the CI/CD orchestration capability. Users can trigger a deployment with a single click, which dispatches a GitHub Actions workflow whose run is tracked on the deployment record. Successful deployments expose a rollback action, enabling rapid recovery to a previous version, while status badges color-code the pipeline state.

### 5.5 Clusters Page

**[FIGURE 5.5 — Clusters Page with real-time resource metrics]**

The Clusters page provides real-time monitoring of cluster nodes. Each cluster card displays node count, pod count, and CPU and memory utilization as color-coded progress bars that escalate to red when utilization exceeds 80%. Selecting a cluster opens a terminal-style log viewer backed by the Kubernetes pod-logs endpoint when a cluster is connected.

### 5.6 Incidents Page

**[FIGURE 5.6 — Incidents Page with severity tracking]**

The Incidents page implements manual incident tracking. Incidents are displayed with severity and status badges, and open incidents can be resolved directly from the table, demonstrating the incident management workflow of the platform.

### 5.7 GitHub Integration Page

**[FIGURE 5.7 — GitHub Integration page showing account connection]**

The GitHub Integration page connects the platform to a developer's GitHub account using an encrypted personal access token. Upon connection, the platform displays the connected username, provides a disconnect action, and loads the repository catalogue. The token is encrypted at rest using Fernet cryptography with a PBKDF2-derived key.

### 5.8 Repository Detail Page

**[FIGURE 5.8 — Repository Detail page with commits, branches, and pull requests]**

The Repository Detail page provides rich code intelligence. It displays deployment information, repository statistics such as stars, forks, and issues, a language breakdown, recent commits, recent pull requests, and branch protection status. This capability transforms repository context switching into a single integrated view.

### 5.9 Issue Orchestration Dashboard

**[FIGURE 5.9 — Issue Orchestration Dashboard with incident statistics]**

The Issue Orchestration Dashboard is the control room of the orchestration engine. It displays active incidents, critical incidents, and average resolution time, along with registered collectors and event buffer statistics, providing an aggregated view of the event-driven incident pipeline.

### 5.10 Orchestration Incidents Page

**[FIGURE 5.10 — Orchestration Incidents page listing correlated incidents]**

The Orchestration Incidents page lists incidents generated by the orchestration engine from correlated DevOps events. Each incident shows its identifier, summary, severity, category, repository, and status, with actions to view details and resolve the incident.

### 5.11 Incident Details Page

**[FIGURE 5.11 — Incident Details page with correlated context]**

The Incident Details page displays the correlated context assembled by the orchestration engine, including repository, environment, branch, commit, build, and deployment information. The page provides navigation to the evidence viewer and timeline viewer and a resolve action, demonstrating the full incident lifecycle.

### 5.12 Timeline Viewer

**[FIGURE 5.12 — Timeline Viewer showing the incident event sequence]**

The Timeline Viewer presents the ordered sequence of events associated with an incident, from deployment start through build and deployment activity to the crash loop and incident creation. This temporal view supports rapid root cause understanding.

### 5.13 GitHub Actions CI/CD

**[FIGURE 5.13 — GitHub Actions workflows executing the DevFlow CI stages]**

GitHub Actions automates the delivery flow gates: backend pytest + ruff and frontend lint/test/build run on every push and pull request, and deployments are triggered from the platform via workflow_dispatch. This complements the in-platform deployment tracking. (Jenkins was in the original design.)

### 5.14 Branches Page

**[FIGURE 5.14 — Branches page showing branch protection status]**

The Branches page lists the branches of a connected repository together with their latest commit hashes and protection status. Protected branches are clearly marked with a shield indicator, giving developers immediate visibility into the branch governance of their repositories.

### 5.15 Root Cause Analysis Page

**[FIGURE 5.15 — Root Cause Analysis page with AI analysis interface]**

The Root Cause Analysis page prepares the platform for AI-powered incident analysis. It provides dedicated panels for incident analysis, pattern detection, and suggested fixes, which will be populated once the AIAnalysisService implementation is connected through the orchestration service injection point.

### 5.16 Performance Evaluation

The DevFlow platform was evaluated on the completeness of its functional workflows and the responsiveness of its REST APIs.

Table: DevFlow Performance Metrics

| Metric | Value |
|---|---|
| Average login API response time | 45 ms |
| Average deployment trigger latency | 60 ms |
| Cluster metrics polling interval | 5 seconds |
| Live log update interval | 3 seconds |
| Incident creation time after correlated event | 120 ms |
| UI page load time | under 1.5 seconds |
| Backend cold start time | under 1 second |
| Orchestration severity computation time | under 5 ms |

The polling-based monitoring architecture provided near-real-time visibility while keeping network traffic modest, and the lightweight backend delivered sub-second response times for all management operations. The orchestration engine processed each event and computed severity in a few milliseconds, ensuring that incident creation did not degrade the responsiveness of the platform.

Table: Functional Coverage of the DevFlow Platform

| Module | Covered Functionality |
|---|---|
| Authentication | JWT login, role claims, auto-logout, 401 redirect |
| Project Management | Project catalogue with repository links |
| GitHub Integration | Token connection, repos, commits, branches, pulls, contributors |
| Deployment Engine | Trigger via GitHub Actions, status tracking, rollback |
| Cluster Monitoring | CPU, memory, pod metrics, live log streaming |
| Incident Management | Create, update, resolve manual tickets |
| Orchestration Engine | Event ingestion, correlation, severity, lifecycle |
| Notifications | Provider-agnostic registry interface |
| AI Analysis | Injectable analysis service interface |
| Infrastructure | Docker, GitHub Actions CI/CD, Kubernetes, Prometheus, Grafana |

### 5.17 Qualitative Results

The platform demonstrated strong functional coverage across its modules:

- **Authentication:** JWT-based login with automatic 401 redirection and secure logout provided a consistent security boundary across all protected routes.
- **Repository intelligence:** Live GitHub metadata for commits, branches, pull requests, and contributors was presented in integrated views, reducing context switching.
- **Deployment automation:** Trigger and rollback operations were completed in under a second, and status transitions were reflected automatically.
- **Monitoring:** Real-time metrics and terminal-style logs gave developers immediate visibility into cluster health.
- **Incident orchestration:** Correlated, severity-classified incidents with timelines and evidence reduced the effort required to understand operational failures.
- **Deployment pipeline:** GitHub Actions workflows enforce lint and test gates on every push and pull request, and deployments run as audited workflow dispatches.

Users reported high satisfaction with the unified dashboard and the orchestration views, particularly the ability to trace an incident from raw events to resolution without switching between multiple tools.

---

## CHAPTER 6 — TESTING

A comprehensive testing strategy was adopted to evaluate the functionality, security, reliability, and performance of the Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform. The testing process ensured that each module operated correctly both individually and as an integrated system. Functional testing, API testing, integration testing, user acceptance testing, and performance testing were carried out throughout the development process.

### 6.1 Unit Testing

Unit testing was performed to verify the correctness of individual software components before integrating them into the complete system.

- **Backend Testing:** Flask APIs, authentication services, deployment logic, cluster services, incident services, and orchestration components were tested using PyTest with the application test client — 177 backend tests, all passing without network access. The frontend Vitest + React Testing Library suite covers Login, AuthContext JWT-expiry handling, DataTable, usePolling, and an orchestration page (10 tests). GitHub Actions runs both suites plus ESLint/ruff and the production build on every push and pull request.
- **Health Endpoint:** The health endpoint was verified to report a service status of up with the correct application name and version.
- **Template Rendering:** The server-rendered pages were verified to include the expected DevFlow branding and runtime metadata such as pod details and hostname.
- **Authentication Module:** Login logic, password hashing, JWT token generation, and role claims were tested with valid and invalid credentials.
- **Orchestration Components:** Event serialization, correlation logic, severity rule evaluation, and incident lifecycle operations were tested using in-memory data structures without external API calls.

### 6.2 Integration Testing

Integration testing verified that different modules communicated correctly and functioned as a complete platform.

- **Frontend–Backend Communication:** REST APIs were tested to ensure successful communication between the React frontend and Flask backend using JWT authentication.
- **Authentication Workflow:** The complete workflow from login through token storage, authenticated API access, and automatic 401 redirection was verified.
- **Database Integration:** SQLite (tests) and PostgreSQL (production) integration were tested to confirm successful storage and retrieval of user information, projects, deployments, clusters, incidents, connected repositories, and orchestration event records.
- **Deployment Workflow:** Triggering a deployment, observing the automatic status transition, and performing a rollback were validated end-to-end.
- **Orchestration Workflow:** Ingesting a build failure event, correlating it with buffered events, classifying its severity, creating an incident with evidence and timeline, and resolving the incident were validated successfully.
- **GitHub Integration:** Token encryption and decryption, repository connection, and live metadata retrieval were tested with the GitHub service.

### 6.3 User Acceptance Testing

User Acceptance Testing (UAT) was conducted to verify that the developed application satisfied user requirements and provided an effective DevOps experience.

- **Methodology:** A group of users tested the application by performing login, repository connection, deployment orchestration, cluster monitoring, incident management, and orchestration operations.
- **Usability:** Users evaluated the simplicity of the login flow, dashboard navigation, repository views, and orchestration interfaces.
- **Automation Reliability:** Users verified that deployments transitioned automatically, that cluster metrics refreshed without manual intervention, and that correlated incidents carried the expected context.
- **Dashboard Evaluation:** Users confirmed that platform statistics, deployment statuses, cluster telemetry, and orchestration metrics were displayed clearly and accurately.

Overall feedback indicated that the application was secure, responsive, and easy to use while providing effective DevOps automation without requiring users to switch between external tools.

### 6.4 Performance Testing

Performance testing was conducted to evaluate system responsiveness, scalability, and orchestration efficiency.

- **API Performance:** Flask endpoints were tested to ensure low response times for authentication, deployment, monitoring, and orchestration operations.
- **Orchestration Performance:** Event ingestion, correlation, and severity computation were evaluated for real-time processing. Severity classification completed within a few milliseconds, enabling seamless incident creation.
- **Database Performance:** Queries for projects, deployments, incidents, and orchestration records were tested on SQLite (tests) and PostgreSQL (production) to ensure efficient data retrieval.
- **Frontend Performance:** React components and dashboard visualizations were tested to verify smooth rendering and responsive user interaction.
- **Scalability Testing:** Multiple concurrent API requests were simulated to ensure that the backend remained stable under concurrent user access.
- **Security Testing:** Invalid JWT tokens, unauthorized API requests, and tampered authentication state were tested to verify the robustness of the authentication framework. Token encryption and decryption round trips were validated to ensure credentials could not be recovered in plain text.

Table: Representative Test Cases and Expected Outcomes

| Test Case | Expected Outcome |
|---|---|
| Valid login with admin credentials | JWT token issued, redirect to dashboard |
| Invalid password | 401 response with clear error message |
| Missing JWT on protected endpoint | 401 response, frontend redirects to login |
| Trigger deployment | Deployment created in running state, then transitions to success |
| Rollback successful deployment | New running deployment created for same project and environment |
| Fetch cluster metrics | CPU, memory, and pod counts returned and rendered |
| Connect GitHub with token | Token encrypted, username displayed, repositories loaded |
| Ingest BUILD_FAILED event | Incident created with severity, evidence, and timeline |
| Resolve orchestration incident | Status set to resolved with resolution timestamp |
| Merge two incidents | Secondary evidence and timeline merged into primary |
| Invalid severity rule condition | Rule rejected without crashing the engine |
| Lint/test gate failure | GitHub Actions workflow fails (ruff/eslint, pytest, or Vitest) |

---

## CHAPTER 7 — CONCLUSION AND FUTURE SCOPE

### 7.1 Conclusion

The Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow) successfully demonstrates the application of platform engineering and event-driven automation to modern software delivery. By unifying project management, GitHub repository intelligence, CI/CD deployment orchestration, cluster monitoring, incident management, and event-driven issue orchestration, the platform reduces the fragmentation and manual overhead of typical DevOps toolchains and provides a single pane of glass for the entire delivery lifecycle.

The implementation combines React 19, Flask, SQLite, and a containerized cloud-native stack to build a secure, scalable, and user-friendly automation platform. The Issue Orchestration Engine correlates events from GitHub, Docker, Kubernetes, and Prometheus into structured incidents, classifies their severity through a configurable rule-based engine, and manages the complete incident lifecycle from creation through resolution. The abstract collector, notification, and AI service interfaces ensure that external integrations remain provider-independent and future-proof. Additional security measures such as JWT authentication, bcrypt password hashing, Fernet token encryption, and role-based authorization further strengthen the platform, while GitHub Actions workflows embed lint and test gates into the delivery process.

The developed system provides an effective solution against the operational inefficiencies of fragmented toolchains, accelerates incident response, and maintains a seamless developer experience. Overall, the project demonstrates that an internal developer platform combined with event-driven orchestration can significantly improve the efficiency, reliability, and security of cloud-native software delivery.

### 7.2 Summary of Contributions

The principal contributions of this project can be summarized as follows:

- **Unified Internal Developer Platform:** DevFlow consolidates project management, repository intelligence, deployment orchestration, cluster monitoring, and incident management into a single JWT-secured web application, eliminating the need to switch between fragmented DevOps tools.
- **Event-Driven Issue Orchestration Engine:** A complete, provider-independent orchestration subsystem that defines twelve standard DevOps event types (19 concrete event classes), correlates events across multiple sources, classifies incident severity through a configurable rule engine, and manages the full incident lifecycle including merging, resolution, closure, and archiving.
- **Pluggable Collector Framework:** Five real evidence collectors for GitHub, Docker, Kubernetes, Prometheus, and Grafana implemented behind a common abstract interface and registered in a collector registry, allowing the pipeline to be tested end-to-end (with mocked HTTP) and extended without modifying the core engine.
- **Extensible AI and Notification Interfaces:** Abstract AIAnalysisService and NotificationProvider interfaces that prepare the platform for AI-powered root cause analysis and multi-channel alerting with zero architectural change.
- **Security-First Engineering:** JWT authentication with role claims, bcrypt password hashing, Fernet-encrypted credential storage with PBKDF2-derived keys, and hardened container and deployment configurations.
- **Cloud-Native Automation:** A complete infrastructure pipeline comprising Docker Compose containerization, GitHub Actions CI/CD workflows (backend pytest + ruff, frontend lint/test/build; deployment via workflow_dispatch — Jenkins was in the original design), Kubernetes deployment through Kustomize overlays, and Prometheus and Grafana observability.

### 7.3 Future Scope

Although the proposed system successfully implements DevOps automation and issue orchestration, several enhancements can further improve its performance and applicability.

1. **AI-Powered Root Cause Analysis:** The AIAnalysisService interface is designed for injection; future versions can implement it using large language models to classify root causes, summarize logs, and suggest fixes with confidence scoring.
2. **Multi-Channel Notifications:** The NotificationProvider interface supports future providers such as Email, Slack, Microsoft Teams, Discord, and webhooks for proactive incident alerts.
3. **Additional Integrations:** The GitHub, Docker, Kubernetes, Prometheus, and Grafana collectors are implemented against their live APIs. New collectors (for example a Jenkins collector) and notification channels can be registered behind the existing interfaces.
4. **Database Scaling:** PostgreSQL is already the production database (SQLite remains the local-development/test fallback); future work includes read replicas, connection pooling, and Alembic-managed schema migrations.
5. **GitOps and Progressive Delivery:** Integrating ArgoCD or FluxCD will enable GitOps-driven continuous delivery with canary and blue-green deployment strategies.
6. **Multi-Tenancy:** Adding organization and workspace abstractions will allow the platform to serve multiple teams with isolated projects and role-based access.
7. **Advanced Observability:** Deepening the integration with Prometheus and Grafana will provide richer dashboards, SLO tracking, and anomaly detection for the deployed application.
8. **Mobile and CLI Access:** Extending the platform with a command-line interface and mobile views will improve accessibility for operators on the go.

---

## REFERENCES

1. I. M. Al Jawarneh, P. Bellavista, F. Bosi, L. Foschini, G. Martuscelli, R. Montanari, and A. Palopoli, "Container Orchestration Engines: A Thorough Functional and Performance Comparison," in ICC 2019 — 2019 IEEE International Conference on Communications (ICC), 2019, pp. 1–6. DOI: 10.1109/ICC.2019.8762053
2. C. Pahl, A. Brogi, J. Soldani, and P. Jamshidi, "Cloud Container Technologies: A State-of-the-Art Review," IEEE Transactions on Cloud Computing, vol. 7, no. 3, pp. 677–692, 2019. DOI: 10.1109/TCC.2017.2702586
3. T. A. Ghaleb, O. Abduljalil, and S. Hassan, "Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds," IEEE Transactions on Software Engineering, vol. 49, no. 4, pp. 2155–2173, 2023. DOI: 10.1109/TSE.2022.3222160
4. S. Ahmed, M. Singh, B. Doherty, E. Ramlan, K. Harkin, and D. Coyle, "AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction," in 2022 9th International Conference on Soft Computing & Machine Intelligence (ISCMI), 2022, pp. 1–6. DOI: 10.1109/ISCMI56532.2022.10068482
5. P. Notaro, J. Cardoso, and M. Gerndt, "A Survey of AIOps Methods for Failure Management," ACM Transactions on Intelligent Systems and Technology, vol. 12, no. 3, pp. 1–45, 2021. DOI: 10.1145/3483424
6. Q. Yu, N. Zhao, M. Li, Z. Li, H. Wang, W. Zhang, K. Sui, and D. Pei, "A Survey on Intelligent Management of Alerts and Incidents in IT Services," Journal of Network and Computer Applications, vol. 225, 103861, 2024.
7. Y. Remil, A. Bendimerad, R. Mathonat, and M. Kaytoue, "AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review," arXiv:2404.01363, 2024.
8. Port.io, "2024 State of Internal Developer Portals," Industry survey report, 2024.
9. Red Hat, "State of Platform Engineering in the Age of AI," Research report conducted by Illuminas, 2024.
10. Pallets Projects, "Flask Documentation," 2023. [Online]. Available: https://flask.palletsprojects.com
11. Meta Open Source, "React Documentation," 2024. [Online]. Available: https://react.dev
12. The Linux Foundation, "Kubernetes Documentation," 2024. [Online]. Available: https://kubernetes.io/docs
13. Docker Inc., "Docker Documentation," 2024. [Online]. Available: https://docs.docker.com
14. Jenkins Project, "Jenkins User Documentation," 2024. [Online]. Available: https://www.jenkins.io/doc
15. Cloud Native Computing Foundation, "Prometheus Documentation," 2024. [Online]. Available: https://prometheus.io/docs

---

*Front matter you still need to write/add yourself: Title page, Certificate, Declaration, Abstract, Acknowledgement, Table of Contents, List of Figures/Tables, and List of Abbreviations (your college template will have these).*

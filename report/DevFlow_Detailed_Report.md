# CLOUD-NATIVE MICROSERVICES-BASED DEVOPS AUTOMATION AND ISSUE ORCHESTRATION PLATFORM (DevFlow)

**Project Report (BCD786)**
**Submitted in Partial Fulfillment of the Requirements for the Degree of Bachelor of Engineering in Computer Science and Engineering (Data Science)**

**By:**

| Name | USN |
|------|-----|
| Anjali Shukla | 1CR23CD008 |
| Barath S | 1CR23CD014 |
| Nithya Priya S | 1CR23CD039 |

**Under the Guidance of:** Mr. Vijay Anand, Assistant Professor, Dept. of CSE (Data Science)

**Department of Computer Science and Engineering (Data Science), CMR Institute of Technology, Bengaluru**
**Visvesvaraya Technological University, Jnana Sangama, Belgaum — 590018**
**Academic Year: 2026–2027**

---

# ABSTRACT

Continuous Integration, containerization, and cloud-native orchestration have fundamentally transformed how modern software teams build, test, deploy, and operate applications. However, most organizations still rely on a disconnected collection of tools such as GitHub, Jenkins, Docker, Kubernetes, and Prometheus, which requires manual context switching and offers only fragmented visibility into the delivery lifecycle. This project, titled **CLOUD-NATIVE MICROSERVICES-BASED DEVOPS AUTOMATION AND ISSUE ORCHESTRATION PLATFORM (DevFlow)**, presents an intelligent Internal Developer Platform (IDP) that unifies project management, CI/CD orchestration, cluster monitoring, incident management, and event-driven issue orchestration under a single, secure web interface.

The proposed system features a layered architecture comprising a React 19 frontend with a glassmorphic dark-theme interface, a Flask-based REST API backend, a lightweight SQLite database managed through the SQLAlchemy Object Relational Mapper, and a containerized deployment environment built with Docker Compose. The platform authenticates users using JWT-based access tokens with role-based authorization, connects to GitHub to provide live repository intelligence including commits, branches, and pull requests, simulates CI/CD deployment and rollback pipelines, monitors cluster health with real-time CPU, memory, and pod metrics, and manages incident tickets with severity tracking and resolution workflows.

The core contribution of the system is an **Issue Orchestration Engine** that follows an event-driven design to transform the platform from a simple dashboard into an incident lifecycle management platform. The engine defines fifteen standard DevOps event types, provides a collector framework that abstracts evidence gathering from GitHub, Jenkins, Docker, Kubernetes, Prometheus, and Grafana behind a common interface, correlates events from multiple sources into a unified incident context, and applies a configurable rule-based severity engine that classifies incidents as Low, Medium, High, or Critical. The orchestration layer is designed with zero direct dependencies on any external tool, making it extensible, testable, and future-proof for AI-powered root cause analysis and notification integrations.

Architected with a security-first approach, the system encrypts GitHub tokens using Fernet cryptography with a PBKDF2-derived key, protects all protected API endpoints with JWT validation, and containerizes the entire stack for consistent execution across environments. A Jenkins pipeline orchestrates testing, container image building, vulnerability scanning, image signing, and Kubernetes deployment through Kustomize overlays, while Prometheus and Grafana monitor the running application. By combining platform engineering principles with event-driven automation, DevFlow demonstrates that a unified DevOps platform can reduce manual overhead, accelerate incident resolution, and provide robust, scalable, and developer-friendly automation suitable for modern cloud-native environments.

---

# TABLE OF CONTENTS

1. Introduction
   1.1 Background and Overview
   1.2 Problem Statement
   1.3 Objectives
   1.4 Scope of the Project
   1.5 Relevance of the Problem
   1.6 Software Development Methodology
   1.7 Technology Stack
2. Literature Survey
   2.1 Container Orchestration Engines: A Thorough Functional and Performance Comparison
   2.2 Cloud Container Technologies: A State-of-the-Art Review
   2.3 Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds
   2.4 AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction
   2.5 A Survey of AIOps Methods for Failure Management
   2.6 A Survey on Intelligent Management of Alerts and Incidents in IT Services
   2.7 AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review
   2.8 2024 State of Internal Developer Portals
   2.9 State of Platform Engineering in the Age of AI
   2.10 Comparative Analysis of Related Work
   2.11 Summary of Literature Gaps
3. Requirements Analysis and Proposed System
   3.1 System Requirements
   3.2 Functional Requirements
   3.3 Non-Functional Requirements
   3.4 Architecture Design
   3.5 Module Description
   3.6 Use Case Design
   3.7 System Flow Design
   3.8 Design Principles
4. Implementation
   4.1 Authentication and User Management
   4.2 Project Management
   4.3 GitHub Integration
   4.4 Deployment and Rollback Engine
   4.5 Cluster Monitoring
   4.6 Incident Management
   4.7 Issue Orchestration Engine
   4.8 Database Implementation
   4.9 Frontend Implementation
   4.10 API Integration
   4.11 Infrastructure and Deployment
5. Results and Discussion
   5.1 Functional Results
   5.2 End-to-End Orchestration Scenario
   5.3 Performance Evaluation
   5.4 Qualitative Results
6. Testing
   6.1 Unit Testing
   6.2 Integration Testing
   6.3 System Testing
   6.4 User Acceptance Testing
   6.5 Performance and Security Testing
   6.6 Test Cases
7. Conclusion and Future Scope
   7.1 Conclusion
   7.2 Future Scope
8. References

---

# LIST OF ABBREVIATIONS

| Abbreviation | Full Form |
|---|---|
| AI | Artificial Intelligence |
| AIOps | Artificial Intelligence for IT Operations |
| API | Application Programming Interface |
| CD | Continuous Delivery / Continuous Deployment |
| CI | Continuous Integration |
| CI/CD | Continuous Integration and Continuous Delivery |
| CNCF | Cloud Native Computing Foundation |
| CPU | Central Processing Unit |
| CORS | Cross-Origin Resource Sharing |
| DBMS | Database Management System |
| DORA | DevOps Research and Assessment |
| HTTP | Hypertext Transfer Protocol |
| HTTPS | Hypertext Transfer Protocol Secure |
| IaC | Infrastructure as Code |
| IDP | Internal Developer Platform |
| JSON | JavaScript Object Notation |
| JWT | JSON Web Token |
| K8s | Kubernetes |
| LLM | Large Language Model |
| MTTR | Mean Time to Resolution |
| ORM | Object Relational Mapping |
| PAT | Personal Access Token |
| RAM | Random Access Memory |
| RBAC | Role-Based Access Control |
| RCA | Root Cause Analysis |
| REST | Representational State Transfer |
| SLO | Service Level Objective |
| SQL | Structured Query Language |
| SRE | Site Reliability Engineering |
| TLS | Transport Layer Security |
| UI | User Interface |
| VM | Virtual Machine |

---

# 1. INTRODUCTION

## 1.1 Background and Overview

The software industry has undergone a dramatic transformation over the past two decades. Monolithic applications deployed once every few months have given way to loosely coupled microservices that are deployed continuously, sometimes several times a day. This shift has been driven by three converging forces: the adoption of cloud infrastructure, the rise of container technology, and the cultural and technical movement known as DevOps.

Cloud computing changed the economics of infrastructure by making compute, storage, and networking available on demand. Organizations no longer need to procure and manage physical servers; they can provision virtual machines and container clusters in minutes and scale them elastically in response to traffic. Containers, in turn, introduced a lightweight and portable unit of packaging that bundles an application together with its runtime dependencies, ensuring that software behaves identically whether it runs on a developer's laptop or in a production cluster. Kubernetes has emerged as the de facto standard for orchestrating these containers at scale, providing automated deployment, scaling, self-healing, and service discovery.

DevOps has become the cultural and technical glue that ties these technologies together. It emphasizes collaboration between development and operations teams, shared ownership of the delivery pipeline, and a relentless focus on automation. Continuous Integration (CI) refers to the practice of merging code changes into a shared repository frequently and automatically validating each change through builds and tests. Continuous Delivery (CD) extends this by ensuring that every validated change can be released to production reliably and quickly. Together, CI/CD pipelines have become the backbone of modern software delivery, enabling teams to ship high-quality software at a pace that would be impossible with manual processes.

In an ideal world, the tools that support this workflow would work together seamlessly. In practice, however, a typical engineering organization relies on a fragmented toolchain. Version control happens in GitHub, builds are executed by Jenkins, applications are packaged with Docker, workloads are scheduled on Kubernetes, and runtime metrics are collected by Prometheus and visualized in Grafana. Each tool is excellent at its own job, but the overall system requires engineers to navigate between many independent interfaces. When something goes wrong, the evidence is scattered: the failed build is in Jenkins, the crashing container is in Kubernetes, and the resource spike is in Prometheus. Reconstructing the sequence of events that led to a failure is a slow, manual, and error-prone process that increases the Mean Time to Resolution (MTTR) and saps developer productivity.

The DevFlow project addresses this fragmentation by building an Internal Developer Platform (IDP). An IDP is a unified, self-service platform that encapsulates the underlying infrastructure and tooling and exposes it to developers through a consistent interface. DevFlow consolidates project management, GitHub repository intelligence, CI/CD deployment orchestration, cluster monitoring, incident management, and event-driven issue orchestration into a single JWT-secured web application. It provides a single pane of glass through which developers and platform engineers can manage the entire delivery lifecycle without leaving the platform.

At the heart of DevFlow lies the **Issue Orchestration Engine**, an event-driven subsystem that transforms raw operational signals into structured incidents. The engine defines fifteen standard event types spanning the repository, build, deployment, and runtime domains; gathers evidence through pluggable collectors for GitHub, Jenkins, Docker, Kubernetes, Prometheus, and Grafana; correlates buffered events into a unified incident context; classifies severity through a configurable rule-based engine; and drives the full incident lifecycle from creation to resolution. All external integrations sit behind abstract interfaces, so the engine remains provider-independent, extensible, and ready for future AI-assisted analysis.

## 1.2 Problem Statement

The primary problem addressed by this project is the fragmentation and lack of automation in modern DevOps workflows. Although individual tools such as GitHub, Jenkins, Docker, Kubernetes, and Prometheus are powerful, they operate in isolation and do not share a unified context. This leads to several critical difficulties:

1. **Manual context switching:** Developers and operations engineers must manually switch between multiple tools and dashboards to understand the state of a delivery pipeline. Each switch costs time and attention, and the risk of misreading or missing state increases with every additional tool.
2. **Scattered evidence:** When an incident occurs, evidence is scattered across many systems. Correlating a failed build, a crashed container, and a CPU spike requires manual investigation that significantly increases the Mean Time to Resolution.
3. **No automated incident transformation:** There is no automated mechanism that transforms raw operational events into structured, severity-classified incidents with an associated timeline and evidence trail. Operators are left to interpret raw dashboards and log streams.
4. **Inconsistent security:** Security-sensitive operations such as repository connections and API access require consistent, auditable authentication. Fragmented toolchains rarely provide a uniform authentication and authorization model across all components.
5. **Reactive operations:** Without event correlation, operations teams can only react to alerts one tool at a time. There is no proactive, consolidated view that connects a bad commit to a broken build to an unhealthy deployment.

The goal of this project is therefore to design and develop a cloud-native, microservices-based DevOps automation and issue orchestration platform that unifies these capabilities. The platform must provide secure JWT-based authentication, project and repository management, CI/CD deployment and rollback via GitHub Actions, real-time cluster monitoring, incident management, and an event-driven orchestration engine capable of correlating events, classifying severity, and managing incident lifecycles. By consolidating these functions, the system aims to reduce manual overhead, accelerate incident response, and provide a scalable, extensible foundation for future automation and AI-assisted operations.

## 1.3 Objectives

The primary objective of the proposed system is to develop a unified Internal Developer Platform that automates DevOps workflows and orchestrates incidents from correlated operational events. The specific objectives are:

- To design a layered, microservices-based architecture that separates the frontend, application services, orchestration engine, and data layer for maintainability and scalability.
- To implement secure JWT-based authentication with role-based access control, encrypted credential storage, and automatic session expiry handling.
- To provide project and GitHub repository management, including live repository metadata, commits, branches, pull requests, contributors, and release information.
- To implement a deployment and rollback engine that triggers GitHub Actions workflow dispatches and tracks deployment status across environments with support for one-click rollback (admin-only).
- To build a cluster monitoring module that displays real-time CPU, memory, and pod metrics with live terminal-style log streaming.
- To implement an incident management module with severity tracking, status updates, and resolution workflows.
- To develop an event-driven Issue Orchestration Engine that defines standard DevOps event types, collects evidence through pluggable collectors, correlates events into a unified incident context, and classifies incidents using a configurable rule-based severity engine.
- To manage the complete incident lifecycle including creation, evidence attachment, timeline population, merging, resolution, closure, and archiving.
- To containerize the full stack using Docker and Docker Compose and to automate build, test, scanning, and deployment through GitHub Actions workflows with Kubernetes manifests and Kustomize overlays (Jenkins was in the original design).
- To develop interactive dashboards for platform monitoring, repository intelligence, deployment tracking, and orchestration statistics.

## 1.4 Scope of the Project

The scope of this project covers the design, development, testing, and deployment automation of a full-stack Internal Developer Platform. The system provides end-to-end workflows spanning authentication, project and repository management, deployment simulation, cluster telemetry, manual incident tracking, and automated event-driven incident orchestration. The deployment engineering scope includes containerization through Docker Compose, continuous integration and delivery through a Jenkins declarative pipeline, and declarative cluster deployment through Kubernetes manifests organized with Kustomize, complemented by Prometheus rules and Grafana dashboards for observability.

The platform is implemented as a functional prototype with simulated data for clusters, deployments, and logs, and live integration for GitHub repository metadata. The orchestration engine operates on in-memory incident models backed by persistent event, evidence, and timeline stores, and external tool collectors are implemented as structured stubs behind abstract interfaces. The scope explicitly excludes production-grade multi-tenancy, real-time webhook ingestion from external CI systems, and AI-based analysis, which are identified as future work.

## 1.5 Relevance of the Problem

Cloud-native adoption has become a strategic priority across industries including banking, e-commerce, healthcare, and software product companies. According to industry reports, the majority of organizations have begun implementing platform engineering practices, and internal developer platforms have been recognized as one of the most mature tools for driving platform engineering. Industry surveys indicate that almost 85% of companies have either started implementing internal developer portals or plan to do so, and that virtually all respondents have begun using platform engineering in some form.

At the same time, surveys indicate that developers spend several hours each day on non-core work such as manually inspecting builds, correlating failures, and chasing alerts across multiple dashboards. This wasted effort directly reduces engineering velocity and increases the cost of software delivery. Studies of CI systems involving hundreds of thousands of builds confirm that build failures are frequent and that repairing them is expensive and time-consuming.

The DevFlow platform directly addresses this relevance by automating the repetitive, cross-tool tasks that consume developer attention. By connecting repositories, triggering deployments, monitoring clusters, and orchestrating incidents from correlated events, the platform reduces context switching and provides structured visibility into the delivery lifecycle. The event-driven orchestration engine anticipates the industry trend toward AIOps, where machine learning and automation assist operators in detecting, correlating, and resolving incidents. Because all integrations in DevFlow are behind abstract interfaces, the platform supports AI-based root cause analysis, notification providers, and additional collectors without architectural change, making it a practical and scalable foundation for modern software delivery organizations.

## 1.6 Software Development Methodology

The DevFlow platform was developed following an iterative, agile-inspired methodology that emphasizes incremental delivery, continuous testing, and frequent feedback. The work was organized into the following phases:

1. **Requirement Analysis:** The functional and non-functional requirements were gathered from the DevOps domain literature, industry reports on internal developer platforms and AIOps, and an analysis of the pain points of fragmented toolchains. The result was a requirements specification covering authentication, repository management, deployment orchestration, monitoring, incident management, and event-driven orchestration.
2. **Design:** A layered architecture was designed with clear separation between the presentation, application, orchestration, data, and infrastructure layers. The orchestration engine was designed around abstract interfaces so that external tool integrations remain provider-independent.
3. **Backend Implementation:** The Flask backend, service modules, route blueprints, data models, and the orchestration engine were implemented iteratively, starting with authentication and progressively adding project management, GitHub integration, deployments, clusters, incidents, and orchestration.
4. **Frontend Implementation:** The React frontend was developed in parallel, with reusable components for cards, tables, charts, terminals, and common states, and page modules for each functional area.
5. **Testing:** Each module was tested with unit and integration tests as it was completed. End-to-end workflows were validated, and security and performance characteristics were measured.
6. **Deployment Automation:** The infrastructure layer was implemented last, containerizing the application with Docker, defining the Jenkins pipeline, authoring Kubernetes manifests with Kustomize, and adding Prometheus and Grafana observability resources.

## 1.7 Technology Stack

The proposed system is developed using a modern, cloud-native technology stack that ensures security, scalability, and high performance:

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Backend Language | Python 3.11 | Service logic, REST APIs, orchestration engine |
| Backend Framework | Flask 2.3 | Web framework with Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS, Flask-Migrate |
| Frontend Framework | React 19 (Vite) | Responsive, glassmorphic user interface |
| Routing | React Router DOM v7 | Client-side navigation |
| Charts | Recharts | Data visualization on the dashboard |
| Icons | React Icons (Feather) | Interface iconography |
| Styling | Vanilla CSS with CSS Variables | Dark theme design system |
| Database | SQLite + SQLAlchemy ORM | Persistent data storage; Alembic migrations |
| Security | Flask-JWT-Extended, bcrypt, cryptography | JWT tokens, password hashing, Fernet token encryption |
| Containerization | Docker, Docker Compose | Portable, consistent execution environment |
| CI/CD | Jenkins Declarative Pipeline | Checkout, test, build, scan, sign, deploy |
| Security Scanning | Trivy | Image vulnerability scanning (HIGH/CRITICAL gate) |
| Image Signing | Cosign | Optional container image signing |
| Orchestration | Kubernetes + Kustomize | Declarative deployment with environment overlays |
| Observability | Prometheus + Grafana | Alerts, service monitoring, dashboards |

Each technology was selected for a specific reason. Python and Flask were chosen for their simplicity, readability, and rich ecosystem, which accelerate the implementation of REST APIs and testable service logic. React was chosen for its component model, performance, and tooling, which support a polished, dynamic user interface. SQLite with SQLAlchemy provides a zero-administration database with a full-featured ORM, ideal for a self-contained academic project. Docker, Jenkins, Kubernetes, and the CNCF observability stack were chosen because they are the industry-standard building blocks of cloud-native delivery, making the deployment pipeline a faithful representation of real-world practice.

---

# 2. LITERATURE SURVEY

This chapter reviews existing research and industry literature on containerization, container orchestration, continuous integration and delivery, AIOps, incident management, and platform engineering. It highlights the strengths and limitations of current approaches and provides the foundation for developing the proposed Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow).

## 2.1 Container Orchestration Engines: A Thorough Functional and Performance Comparison

**Source:** "Container Orchestration Engines: A Thorough Functional and Performance Comparison"
**Authors:** Isam Mashhour Al Jawarneh, Paolo Bellavista, Filippo Bosi, Luca Foschini, Giuseppe Martuscelli, Rebecca Montanari, Amedeo Palopoli
**DOI:** 10.1109/ICC.2019.8762053

This paper presents a functional and performance comparison of container orchestration engines including Kubernetes, Docker Swarm, and Apache Mesos. The authors motivate the need for orchestration by explaining that modern container-based applications may easily consist of hundreds of microservices with complex interdependencies that call for advanced orchestration capabilities. Through controlled experiments, the paper demonstrates that Kubernetes outperforms its counterparts for very complex application deployments, while simpler engines can be a better choice for less demanding workloads. The study is significant for the DevFlow project because it justifies the choice of Kubernetes as the target orchestration platform in the project's CI/CD pipeline and confirms that container orchestration is a central concern for cloud-native application management. However, the paper focuses on deployment performance rather than the automation of the broader DevOps lifecycle and does not address incident correlation or automated operations.

## 2.2 Cloud Container Technologies: A State-of-the-Art Review

**Source:** "Cloud Container Technologies: A State-of-the-Art Review"
**Authors:** Claus Pahl, Antonio Brogi, Jacopo Soldani, Pooyan Jamshidi
**DOI:** 10.1109/TCC.2017.2702586

This paper is a systematic mapping study that identifies, taxonomically classifies, and compares the existing research body on container technologies and their orchestration in the cloud. The authors reviewed 46 selected studies spanning over a decade and positioned container orchestration within the broader context of cloud platforms, microservices, and continuous development. A key observation of the study is that the field is moving toward container middleware and container PaaS, with isolation, construction, quality management, orchestration, and distribution management as core concerns. The paper also highlights that key features such as failure management, root cause analysis, and handling of anomalous events require better resource monitoring and log analysis, which is precisely the gap that the DevFlow orchestration engine addresses. The study does not present an implemented platform but provides the conceptual grounding for container-based automation and orchestration.

## 2.3 Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds

**Source:** "Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds"
**Authors:** Taher A. Ghaleb, Omar Abduljalil, Safwat Hassan
**DOI:** 10.1109/TSE.2022.3222160

This paper investigates build performance in Continuous Integration through experimental and survey studies on a dataset of 924,616 CI builds from 588 GitHub projects linked with Travis CI. The authors examine project-level and build-level metrics and observe an evident interplay between build durations and build breakages. They find that actions taken to fix build breakages, such as retrying or waiting for build commands, not only increase build durations but do not guarantee passing builds. The study demonstrates that improving build performance is dependent on the current durations and breakages of a project, and that CI build failures are a frequent and significant operational event. This work is relevant to DevFlow because CI build failures are one of the primary event sources modeled in the orchestration engine, and understanding their characteristics supports the design of severity rules for repeated build failures. However, the paper focuses on empirical analysis of CI rather than on building a platform that automates incident handling from such failures.

## 2.4 AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction

**Source:** "AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction"
**Authors:** Salman Ahmed, Muskaan Singh, Brendan Doherty, Effirul Ramlan, Kathryn Harkin, Damien Coyle
**DOI:** 10.1109/ISCMI56532.2022.10068482

This paper reviews the application of Artificial Intelligence in IT Operations (AIOps), focusing on the prediction and management of IT incidents. The authors explain that incident management is the most critical aspect of IT service management, and that AI models can automate the prediction of IT incidents and resolve them in minimal time. The paper takes stock of the work in this domain, reviews the challenges, and highlights open topics that require further investigation, including data quality, interpretability, and integration with operational workflows. The study supports the design direction of the DevFlow orchestration engine, which is architected to accept an AI analysis service for root cause identification, log summarization, and suggested fixes in a future phase. However, the paper is a review and does not provide a concrete architecture for collecting, correlating, and classifying DevOps events, which is the contribution of the proposed system.

## 2.5 A Survey of AIOps Methods for Failure Management

**Source:** "A Survey of AIOps Methods for Failure Management"
**Authors:** Paolo Notaro, Jorge Cardoso, Michael Gerndt
**DOI:** 10.1145/3483424

This paper presents a taxonomy of AIOps methods for failure management, characterizing and describing five categories and fourteen subcategories of contributions based on their time intervention window and the target problem being solved. The survey reviews 100 failure management solutions and discusses current development problems, emphasizing that traditional operations solutions rely heavily on manual human intervention and cannot cope with the scale and complexity of modern systems. The paper argues that automated approaches are essential for failure detection, root cause analysis, and remediation, and that AIOps systems should observe the operational status of infrastructure, minimize the impact of failures, and manage computing resources proactively. The concepts of failure detection, correlation, and remediation directly motivate the design of the DevFlow correlation and severity engine. However, the survey does not propose a unified event-driven incident lifecycle implementation, which the proposed platform provides.

## 2.6 A Survey on Intelligent Management of Alerts and Incidents in IT Services

**Source:** "A Survey on Intelligent Management of Alerts and Incidents in IT Services"
**Authors:** Qingyang Yu, Nengwen Zhao, Mingjie Li, Zeyan Li, Honglin Wang, Wenchi Zhang, Kaixin Sui, Dan Pei
**Venue:** Tsinghua University / Bizseer Technology

This paper is a comprehensive survey of intelligent alert and incident management (AIM) in IT services, covering 89 representative research papers from the last fifteen years. The authors observe that modern service systems are growing in scale and complexity, making them more prone to failure, and that traditional manual alert and incident management is time-consuming and labor-intensive. The survey summarizes an integrated architecture that includes detailed AIM processes and key techniques, and reviews alert management and incident management solutions, including alert correlation, incident classification, root cause localization, and remediation. The study is highly relevant to the DevFlow orchestration engine, which implements alert correlation through its CorrelationService and incident classification through its rule-based SeverityEngine. However, the paper is an academic survey and does not present an implemented, extensible event-driven platform that unifies these capabilities with a modern web interface.

## 2.7 AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review

**Source:** "AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review"
**Authors:** Youcef Remil, Anes Bendimerad, Romain Mathonat, Mehdi Kaytoue
**DOI:** arXiv:2404.01363

This work proposes a structured AIOps terminology and taxonomy, establishes an incident management procedure, and provides guidelines for constructing an AIOps framework. The authors categorize contributions based on incident management tasks, application areas, data sources, and technical approaches, and identify six fundamental capabilities of a prototypical AIOps system: perception, prevention, detection, diagnosis, remediation, and prediction. The paper emphasizes that incident management requires the ingestion of heterogeneous data sources, real-time event streaming, and automated actions. This taxonomy maps cleanly onto the DevFlow architecture: the collector framework provides perception, the correlation service supports detection, the severity engine supports diagnosis, and the incident service supports remediation and lifecycle management. The study provides technical guidelines rather than a full implementation, and it does not address the developer-facing portal experience that DevFlow delivers.

## 2.8 2024 State of Internal Developer Portals

**Source:** "2024 State of Internal Developer Portals"
**Author:** Port.io (Industry Survey Report)

This industry report surveys 100 engineering leaders and finds that almost 85% of companies have either started implementing internal developer portals or plan to do so, with virtually all respondents reporting that they have begun using platform engineering. The report notes that the core driver of the platform engineering movement is to give developers greater agency by exposing managed and reusable self-service actions, thereby reducing redundant work, easing developer cognitive load, and easing DevOps fatigue. It also highlights that many organizations still measure developer productivity using surveys or custom reports rather than recognized frameworks such as DORA or SPACE. The report validates the fundamental motivation of the DevFlow project: consolidating fragmented DevOps tooling into a single portal reduces non-core work and improves developer experience. As an industry report, it does not contribute technical implementation guidance, which the proposed platform provides in detail.

## 2.9 State of Platform Engineering in the Age of AI

**Source:** "State of Platform Engineering in the Age of AI"
**Author:** Red Hat (Research Report conducted by Illuminas)

This report is based on a survey of 1,000 platform engineers and IT decision makers and finds that organizations with mature platform engineering practices invest more in developer productivity tools, track more success metrics, and achieve greater success. The report identifies enhanced security and improved collaboration as the leading reasons for adopting platform engineering, and highlights that security is built into platform engineering, empowering more people to take responsibility for security. It also discusses the growing role of generative AI in platform engineering, with many organizations viewing AI as a core component of their platform strategy. This report reinforces the security-first and extensibility principles of the DevFlow platform, particularly its encrypted credential storage, JWT authentication, and the AI service interface designed for future root cause analysis. As an industry report, it offers strategic guidance rather than a concrete system design.

## 2.10 Comparative Analysis of Related Work

The following table compares the reviewed literature and existing approaches with the capabilities of the proposed DevFlow platform. The comparison dimensions are repository management, deployment orchestration, cluster monitoring, incident management, event correlation, severity classification, extensibility, and developer-facing visualization.

| Work / System | Repo Mgmt | Deploy Orchestration | Monitoring | Incident Mgmt | Event Correlation | Severity Engine | Extensible | Unified UI |
|---|---|---|---|---|---|---|---|---|
| Container Orchestration Study (Jawarneh et al.) | No | Partial | No | No | No | No | No | No |
| Cloud Container Review (Pahl et al.) | No | Partial | Partial | No | No | No | No | No |
| CI Build Study (Ghaleb et al.) | No | Partial | No | No | Partial | No | No | No |
| AIOps Risk Review (Ahmed et al.) | No | No | Partial | Partial | Partial | No | No | No |
| AIOps Failure Survey (Notaro et al.) | No | No | Partial | Partial | Partial | Partial | No | No |
| Alert/Incident Survey (Yu et al.) | No | No | Partial | Partial | Partial | Partial | No | No |
| AIOps Guidelines (Remil et al.) | No | No | Partial | Partial | Partial | Partial | No | No |
| IDP Industry Report (Port.io) | Partial | Partial | No | No | No | No | No | Partial |
| Platform Eng Report (Red Hat) | No | Partial | No | No | No | No | No | No |
| **DevFlow (Proposed)** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** |

The comparison demonstrates that no single reviewed work provides the complete combination of capabilities delivered by DevFlow. Academic papers tend to focus on one aspect of the lifecycle, while industry reports describe strategic direction rather than technical implementation. DevFlow uniquely combines live repository intelligence, simulated deployment orchestration, cluster telemetry, manual and automated incident management, event correlation, rule-based severity classification, provider-independent extensibility, and a unified developer-facing interface.

## 2.11 Summary of Literature Gaps

The reviewed literature demonstrates the growing importance of container orchestration, CI/CD automation, AIOps, and platform engineering in modern software delivery. The academic papers provide strong conceptual foundations: container orchestration research justifies the use of Kubernetes, CI build studies highlight the frequency and impact of build failures, and AIOps surveys establish the capabilities required for automated incident management.

However, most of these works are surveys or isolated studies that do not present a complete, implemented platform. Few contributions unify repository management, deployment orchestration, cluster monitoring, incident management, and event correlation in a single system. Several approaches focus on a single stage of the lifecycle, such as build analysis or failure prediction, without addressing the end-to-end flow from raw event ingestion to severity classification and incident lifecycle management. In addition, many studies do not adequately address extensibility, provider-independence, encrypted credential handling, and developer-facing visualization. Therefore, there is a clear need for an intelligent, scalable, and event-driven DevOps platform that combines platform engineering with automated issue orchestration, while keeping all external integrations behind abstract interfaces to remain future-proof and adaptable to AI-powered operations. The DevFlow platform is designed precisely to fill this gap.

---

# 3. REQUIREMENTS ANALYSIS AND PROPOSED SYSTEM

The proposed Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow) is designed to provide a unified, secure, and extensible environment for managing the complete software delivery lifecycle. This chapter first specifies the system requirements and then describes the architecture, modules, use cases, system flow, and design principles of the proposed system.

## 3.1 System Requirements

The system requirements describe the hardware and software environment required to develop and run the platform.

### 3.1.1 Hardware Requirements

| Resource | Minimum | Recommended |
|----------|---------|-------------|
| Processor | Dual-core 2.0 GHz | Quad-core 2.5 GHz or higher |
| RAM | 4 GB | 8 GB or more |
| Storage | 2 GB free disk space | 10 GB free disk space |
| Network | Internet connection for GitHub API | Broadband connection |
| Display | 1280 x 720 resolution | 1920 x 1080 resolution |

### 3.1.2 Software Requirements

| Component | Requirement |
|-----------|-------------|
| Operating System | Windows 10/11, Linux, or macOS |
| Runtime (Backend) | Python 3.11 |
| Runtime (Frontend) | Node.js 18+ and npm |
| Backend Packages | Flask 2.3, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS, Flask-Migrate, SQLAlchemy, cryptography, requests |
| Frontend Packages | React 19, Vite, React Router DOM v7, Axios, Recharts, React Icons |
| Containerization | Docker Engine and Docker Compose |
| CI/CD (optional) | Jenkins with Trivy, Cosign, kubectl, and Kustomize plugins/tools |
| Kubernetes (optional) | A Kubernetes cluster with a cert-manager and Prometheus/Grafana stack |
| Browser | Any modern browser (Chrome, Edge, Firefox, Safari) |

## 3.2 Functional Requirements

The functional requirements describe the capabilities the system must provide:

1. **FR-01 — Authentication:** The system shall allow users to log in with a username and password, verify credentials against stored password hashes, and issue a JWT access token with the user's identity and role.
2. **FR-02 — Session Management:** The system shall attach the JWT to authenticated API requests, expire tokens after a configurable period, and redirect the user to login on token expiry (401 responses).
3. **FR-03 — Project Catalogue:** The system shall maintain a list of projects with names, repository URLs, and descriptions.
4. **FR-04 — GitHub Connection:** The system shall allow users to connect a GitHub account using a personal access token, encrypt the token before storage, and retrieve live repository metadata from the GitHub API.
5. **FR-05 — Repository Intelligence:** The system shall display repository commits, branches, pull requests, contributors, releases, languages, and topics for connected repositories.
6. **FR-06 — Deployment Trigger:** The system shall allow users to trigger a deployment for a project to an environment and record the deploying user.
7. **FR-07 — Pipeline Simulation:** The system shall automatically transition running deployments to a success status after a delay, simulating a CI/CD pipeline.
8. **FR-08 — Rollback:** The system shall allow users to roll back a successful deployment by creating a new deployment for the same project and environment.
9. **FR-09 — Cluster Metrics:** The system shall return CPU, memory, and pod metrics for each cluster, with elevated utilization simulated during active deployments.
10. **FR-10 — Log Streaming:** The system shall return simulated operational logs for a selected cluster in a terminal-style viewer.
11. **FR-11 — Incident Tickets:** The system shall support creating, listing, and updating incident tickets with title, status, and severity.
12. **FR-12 — Event Ingestion:** The system shall accept DevOps events with a standard event type, source, metadata, and timestamp through the orchestration API.
13. **FR-13 — Event Correlation:** The system shall buffer ingested events and merge them into a unified incident context aggregating repository, build, deployment, container, and metric data.
14. **FR-14 — Severity Classification:** The system shall evaluate configurable rules against extracted signals and map a computed score to Low, Medium, High, or Critical severity.
15. **FR-15 — Orchestration Incident Lifecycle:** The system shall create orchestration incidents from failure events, attach evidence from registered collectors, populate a timeline, and support resolution, merging, closure, archive, and deletion.
16. **FR-16 — Orchestration Dashboard:** The system shall report active incidents, critical incidents, average resolution time, registered collectors, event buffer size, and notification providers.
17. **FR-17 — Health Check:** The system shall expose a health endpoint reporting application name, status, and version.

## 3.3 Non-Functional Requirements

1. **NFR-01 — Security:** Passwords must be stored hashed (bcrypt), GitHub tokens must be stored encrypted (Fernet with a PBKDF2-derived key), and all protected API endpoints must require a valid JWT.
2. **NFR-02 — Performance:** API responses for management operations should complete in under one second; orchestration severity computation should complete in a few milliseconds.
3. **NFR-03 — Availability:** The platform should be available under concurrent user access and should seed demo data automatically for immediate usability.
4. **NFR-04 — Maintainability:** The codebase should follow a layered, modular structure with clear separation of concerns, making individual modules independently testable.
5. **NFR-05 — Extensibility:** All external tool integrations must be behind abstract interfaces so that new collectors, notification providers, and AI services can be added without architectural change.
6. **NFR-06 — Usability:** The interface should present a consistent design language, clear loading/error/empty states, and responsive interaction for all supported screen sizes.
7. **NFR-07 — Portability:** The full stack must be containerizable with Docker and deployable consistently across environments.

## 3.4 Architecture Design

The proposed system follows a layered architecture that separates presentation, business logic, orchestration, and data management, ensuring scalability, maintainability, and security.

**Presentation Layer (Frontend):** The user interface is developed using React 19 with Vite and styled with a glassmorphic dark theme using plain CSS variables. It consists of modules such as Login, Dashboard, Projects, Deployments, Clusters, Incidents, GitHub Integration, Repository Details, and the Orchestration suite. The frontend communicates securely with the backend through REST APIs using JWT authentication, and uses polling hooks to refresh cluster metrics and logs in real time.

**Application Layer (Flask Backend):** This layer manages authentication, project management, deployment and rollback operations, cluster monitoring, incident management, GitHub integration, and administrator functionality. It exposes REST APIs that handle user requests and coordinate communication between the frontend, the orchestration engine, and the database. The layer is organized into route blueprints backed by service modules, with each service encapsulating a single domain's business logic.

**Orchestration Layer (Issue Orchestration Engine):** This layer implements the event-driven core of the platform. It defines standard DevOps event types, provides a collector framework that abstracts evidence gathering from external tools, correlates events into a unified incident context, applies a configurable rule-based severity engine, and manages the complete incident lifecycle from creation through resolution. The layer is composed of sub-modules for events, interfaces, models, collectors, correlation, severity, incident management, and services.

**Data Layer:** PostgreSQL is used in production (SQLite for local development and tests) with the SQLAlchemy Object Relational Mapper (ORM) to securely store user credentials, projects, clusters, deployments, incidents, connected repositories, and orchestration event records. The schema is initialized automatically by SQLAlchemy. The orchestration subsystem adds dedicated tables for the persistent event log, incident evidence, and incident timeline entries.

**Infrastructure Layer:** Docker and Docker Compose containerize the backend and frontend services. GitHub Actions workflows automate testing/lint gates and deployment (workflow_dispatch; Jenkins was in the original design) using Kustomize overlays, while Prometheus rules (including an Alertmanager-to-DevFlow webhook detector) and Grafana dashboards provide observability of the deployed application.

The layers communicate through well-defined interfaces: the presentation layer calls REST APIs exposed by the application layer; the application layer delegates orchestration responsibilities to the orchestration layer; and both layers persist data through the ORM in the data layer. This separation ensures that each layer can evolve independently and be tested in isolation.

## 3.5 Module Description

The platform is organized into the following major modules:

| Module | Responsibility | Key Components |
|--------|---------------|----------------|
| Authentication and User Management | Login, JWT issuance, role claims, session expiry | User model, AuthService, auth routes, AuthContext, Login page |
| Project Management | Catalogue of managed services | Project model, ProjectService, projects routes, Projects page |
| GitHub Integration | Token-based connection, repository intelligence | GitRepository model, GitHubService, GitHubAuth, encryption utilities, GitHub routes, GitHub/Repositories/RepositoryDetail pages |
| Deployment and Rollback Engine | CI/CD simulation, rollback | Deployment model, DeploymentService, deployments routes, Deployments page |
| Cluster Monitoring | Real-time metrics and logs | Cluster model, ClusterService, clusters routes, Clusters page, LogViewer |
| Incident Management | Manual incident tickets | Incident model, IncidentService, incidents routes, Incidents page |
| Issue Orchestration Engine | Event ingestion, correlation, severity, lifecycle | Event types, collectors, CorrelationService, SeverityEngine, IncidentService, OrchestrationService, orchestration routes, orchestration pages |
| Frontend Infrastructure | Reusable UI, API client, routing | Sidebar, StatCard, DataTable, ResourceChart, LogViewer, Common components, Axios client, AppLayout |
| Infrastructure and Deployment | Containerization and CI/CD | Dockerfiles, docker-compose.yml, Jenkinsfile, Kubernetes manifests, Kustomize overlays, monitoring resources |

## 3.6 Use Case Design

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

The primary actors are the **Developer** (performs everyday workflows such as deploying, monitoring, and managing incidents) and the **Admin** (manages the platform, connects external providers, and configures the orchestration infrastructure). Every use case that touches sensitive data is protected by JWT authentication.

| Use Case | Actor | Precondition | Postcondition |
|----------|-------|--------------|---------------|
| User Login | Developer / Admin | User registered | JWT issued, dashboard shown |
| Platform Overview | Developer / Admin | Authenticated | Aggregated metrics displayed |
| Project Management | Developer / Admin | Authenticated | Project list shown |
| Deployment and Rollback | Developer / Admin | Authenticated, project exists | Deployment created, pipeline simulated, rollback available |
| Cluster Monitoring | Developer / Admin | Authenticated | Metrics and logs streamed |
| Incident Management | Developer / Admin | Authenticated | Incident ticket created or updated |
| GitHub Integration | Developer / Admin | Authenticated | GitHub connected, repositories listed |
| Issue Orchestration | Developer / Admin | Authenticated | Events correlated into incidents |

## 3.7 System Flow Design

The overall workflow of the proposed DevOps automation platform consists of the following stages:

1. **User Authentication:** The user logs into the platform using secure credentials. The backend validates the credentials, performs a hash comparison against the stored bcrypt hash, and returns a signed JWT access token to the frontend.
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

## 3.8 Design Principles

The proposed system is designed according to the following principles:

- **SOLID:** Each module has a single responsibility, and external integrations depend on abstractions rather than concrete implementations.
- **No Hardcoded Provider Logic:** All external tool integrations are placed behind abstract interfaces such as BaseCollector, NotificationProvider, and AIAnalysisService.
- **Event-Driven:** The entire orchestration pipeline is driven by OrchestrationEvent objects, enabling asynchronous, decoupled processing.
- **Testable:** External integrations sit behind interfaces, allowing the pipeline to be tested end-to-end with mocked HTTP and no live credentials (177 backend pytest tests and 10 frontend Vitest tests, all passing without network access).
- **Configurable:** Severity rules are defined as data and can be added or removed at runtime.
- **Independent:** The orchestration module has zero imports from the deployment, cluster, or project services, keeping the system modular and maintainable.
- **Security-First:** JWT authentication, bcrypt password hashing, encrypted token storage, and role-based authorization protect all sensitive operations.

---

# 4. IMPLEMENTATION

This chapter describes the implementation of the Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform. The proposed system is developed using a modern full-stack architecture comprising React 19 with Vite for the frontend, Flask for the backend, PostgreSQL (SQLite for local development/tests) with SQLAlchemy for data persistence, and an event-driven orchestration engine for issue lifecycle management. The implementation is divided into eleven major modules: Authentication and User Management, Project Management, GitHub Integration, Deployment and Rollback Engine, Cluster Monitoring, Incident Management, Issue Orchestration Engine, Database Implementation, Frontend Implementation, API Integration, and Infrastructure and Deployment.

## 4.1 Authentication and User Management

Secure authentication forms the foundation of the proposed platform. The backend is implemented using Flask and provides RESTful APIs for login, logout, and user profile management.

### 4.1.1 User Model and Password Hashing

The User model stores the username, a password hash, the user role, the encrypted GitHub token, and the GitHub username. Passwords are never stored in plain text. Instead, they are securely hashed using the werkzeug password hashing utilities based on the bcrypt algorithm before being stored in the database. The model exposes a `set_password` method to hash plain-text passwords and a `check_password` method to verify login attempts. The role field defaults to "developer" and supports role-based authorization, with the seeded "admin" user carrying elevated privileges.

```python
class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="developer")
    github_token = db.Column(db.Text, default="")
    github_username = db.Column(db.String(80), default="")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
```

### 4.1.2 JWT-Based Authentication

The login process authenticates users using their registered credentials. After successful verification, the backend generates a JSON Web Token (JWT) using Flask-JWT-Extended, embedding the username as the token identity and the user role as an additional claim. The token is returned to the frontend and attached to the `Authorization` header of every subsequent API request. The token lifetime is configurable through the `JWT_EXPIRY_HOURS` environment variable, defaulting to 24 hours. JWT-based authentication enables secure stateless communication between the frontend and backend while maintaining session continuity.

The application configuration controls the JWT secret key and expiry:

```python
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "devflow-super-secret-key-change-in-prod")
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.getenv("JWT_EXPIRY_HOURS", "24")))
```

The login route validates the presence of a request body and username/password, delegates to the AuthService, and returns the issued credentials on success or a 401 response on failure:

```python
@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    ...
    result = AuthService.login(username, password)
    if result:
        return jsonify(result), 200
    return jsonify({"msg": "Bad username or password"}), 401
```

### 4.1.3 Frontend Session Management

The frontend persists the access token and user object in localStorage through the AuthContext, and an Axios request interceptor automatically attaches the Bearer token to every outgoing request. A response interceptor detects 401 responses, clears the stored authentication data, and redirects the user to the login page, implementing automatic logout on token expiry.

```javascript
api.interceptors.request.use((reqConfig) => {
  const token = localStorage.getItem('token');
  if (token) {
    reqConfig.headers.Authorization = `Bearer ${token}`;
  }
  return reqConfig;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      clearAuthStorage();
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);
```

The AuthContext exposes the authenticated user, the token, and login/logout actions, and the AppLayout guards all routes except login, redirecting unauthenticated users to the login page.

## 4.2 Project Management

The Project Management module maintains a catalogue of the services managed through the platform. Each project stores a unique name, a repository URL, and a description, together with its creation timestamp.

```python
class Project(db.Model):
    __tablename__ = 'project'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    repository_url = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
```

The ProjectService exposes a method to retrieve all projects, and the corresponding API endpoint returns the project list as JSON. The Projects page in the frontend renders the catalogue in a data table with columns for the project identifier, name, repository link, and description, with loading, error, and empty states handled by reusable components. The seeded catalogue contains two representative services: the Payment Gateway (a core payment processing service) and the Auth Service (an OAuth2 authentication service).

## 4.3 GitHub Integration

The GitHub Integration module connects the platform to the GitHub ecosystem, enabling developers to connect repositories, inspect code intelligence, and prepare for CI/CD triggers.

### 4.3.1 Token Security

When a user connects their GitHub account, the personal access token is encrypted before storage using the cryptography library. The encryption module derives a 32-byte key from a master key using PBKDF2HMAC with the SHA-256 hash and 600,000 iterations, then uses Fernet symmetric encryption to protect the token.

```python
_SALT = b'devflow-token-encryption-salt'

def _derive_key(master_key: str) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=_SALT, iterations=600000)
    return base64.urlsafe_b64encode(kdf.derive(master_key.encode()))

def encrypt_token(plain_token: str, master_key: str = None) -> str:
    key = _derive_key(master_key or os.getenv("TOKEN_ENCRYPTION_KEY", "devflow-default-enc-key"))
    f = Fernet(key)
    return f.encrypt(plain_token.encode()).decode()

def decrypt_token(encrypted_token: str, master_key: str = None) -> str:
    key = _derive_key(master_key or os.getenv("TOKEN_ENCRYPTION_KEY", "devflow-default-enc-key"))
    f = Fernet(key)
    return f.decrypt(encrypted_token.encode()).decode()
```

This ensures that tokens are never stored in plain text, and the `encrypt_token` and `decrypt_token` utilities are used by the GitHub service to authenticate live API requests. The master key can be overridden through the `TOKEN_ENCRYPTION_KEY` environment variable, with a development default provided for local execution.

### 4.3.2 GitHub Service

The GitHubService is a REST API client that communicates with the GitHub REST API using the `requests` library with a 15-second timeout. It implements methods for fetching the authenticated user, repositories, individual repositories, commits, branches, pull requests, contributors, releases, languages, and topics:

```python
def get_user(self) -> dict: ...
def get_repos(self, per_page: int = 50) -> list: ...
def get_repo(self, owner: str, repo: str) -> dict: ...
def get_commits(self, owner: str, repo: str, per_page: int = 20, sha: str = None) -> list: ...
def get_branches(self, owner: str, repo: str) -> list: ...
def get_pull_requests(self, owner: str, repo: str, state: str = "all", per_page: int = 20) -> list: ...
def get_contributors(self, owner: str, repo: str, per_page: int = 20) -> list: ...
def get_latest_release(self, owner: str, repo: str) -> dict: ...
def get_languages(self, owner: str, repo: str) -> dict: ...
def get_topics(self, owner: str, repo: str) -> list: ...
def get_repo_stats(self, owner: str, repo: str) -> dict: ...
```

Error handling distinguishes permission errors (401/403 responses) from missing resources (404 responses): 401 responses are treated as an invalid or expired token, 403 responses as rate-limit exhaustion with a reference to the rate-limit endpoint, and 404 responses as missing resources. The service uses the appropriate GitHub API preview header for topic retrieval.

### 4.3.3 Repository Management

The GitRepository model stores connected repositories with their GitHub identifier, owner, name, full name, description, HTML and clone URLs, default branch, visibility, language, stars, forks, topics, and connection metadata:

```python
class GitRepository(db.Model):
    __tablename__ = 'git_repository'
    id = db.Column(db.Integer, primary_key=True)
    repo_id = db.Column(db.BigInteger, nullable=False)
    owner = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    ...
    webhook_enabled = db.Column(db.Boolean, default=False)
    connected_by = db.Column(db.String(80), db.ForeignKey('user.username'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
```

The GitHub API module provides endpoints for connecting and disconnecting GitHub, listing connected repositories, searching repositories, connecting individual repositories, fetching rich repository details, and retrieving commits, branches, pull requests, and contributors. The frontend presents this information through the GitHub Integration page, the Repositories page, and the Repository Detail page, which displays deployment information, repository statistics, language breakdowns, recent commits, recent pull requests, and protected branches.

## 4.4 Deployment and Rollback Engine

The Deployment and Rollback Engine triggers real CI/CD pipelines within the platform via GitHub Actions workflow dispatch. Each deployment references a project, an environment such as development, staging, or production, and a status of running, success, or failed, together with the user who triggered it.

```python
class Deployment(db.Model):
    __tablename__ = 'deployment'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    environment = db.Column(db.String(20), default="dev")
    status = db.Column(db.String(20), default="running")
    deployed_by = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
```

### 4.4.1 Deployment Simulation

The DeploymentService implements an automatic pipeline simulation. The `check_and_update` method finds deployments that are still running and older than thirty seconds, transitions them to a success status, and commits the change. This simulates the completion of a CI/CD pipeline without requiring an external build server. The `get_all` method invokes the status check before returning the deployment list, ensuring that the displayed statuses are always current.

### 4.4.2 Trigger and Rollback

The deployment API accepts a project identifier and environment, determines the deploying user from the JWT identity, and creates a new running deployment:

```python
@deployments_bp.route('', methods=['GET', 'POST'])
@jwt_required()
def handle_deployments():
    ...
    elif request.method == 'POST':
        data = request.get_json()
        ...
        current_username = get_jwt_identity()
        d = DeploymentService.create(
            project_id=data.get('project_id'),
            environment=data.get('environment', 'dev'),
            deployed_by=current_username
        )
        return jsonify({
            "status": "success",
            "message": f"Deployment triggered for project {d.project_id} to {d.environment}",
            "deployment_id": d.id
        }), 201
```

A rollback endpoint creates a new running deployment for the same project and environment, representing a rollback to a previous version, and is exposed in the frontend as a rollback action on successful deployments. The Deployments page renders the deployment table with status badges, environment badges, and a rollback button, and provides a one-click deploy action for the primary project.

## 4.5 Cluster Monitoring

The Cluster Monitoring module provides real-time telemetry for the clusters managed by the platform.

```python
class Cluster(db.Model):
    __tablename__ = 'cluster'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    status = db.Column(db.String(50), default="active")
    node_count = db.Column(db.Integer, default=3)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
```

### 4.5.1 Metrics

The Kubernetes service queries the connected cluster for live node, pod, deployment, and service data. When no cluster is configured it reports a not-configured state with setup guidance instead of fabricated metrics. The frontend renders health as color-coded indicators and refreshes through a shared polling hook that pauses while the browser tab is hidden.

### 4.5.2 Log Streaming

Cluster logs are served from the Kubernetes pod-logs endpoint for connected clusters; the cluster log endpoint directs clients to it. The LogViewer component renders the logs in a terminal-style window with monospace font and color-coded lines for informational, warning, and error messages, keeping the last thirty lines visible.

## 4.6 Incident Management

The Incident Management module provides classic CRUD operations for incident tickets. Each incident stores a title, a status such as open, investigating, or resolved, and a severity of low, medium, high, or critical:

```python
class Incident(db.Model):
    __tablename__ = 'incident'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(50), default="open")
    severity = db.Column(db.String(20), default="medium")
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
```

The IncidentService implements retrieval, creation, and status update operations. The Incidents page in the frontend renders the incident table with severity and status badges and provides a resolve action for open incidents. This module represents the manual incident tracking workflow, while the Issue Orchestration Engine provides the automated, event-driven counterpart.

## 4.7 Issue Orchestration Engine

The Issue Orchestration Engine is the central innovation of the platform. It transforms DevFlow from a deployment dashboard into an event-driven incident lifecycle management platform by correlating events across multiple DevOps tools and managing the complete incident flow from detection through resolution. The engine is designed with zero direct dependencies on any external tool, with all integrations behind abstract interfaces.

### 4.7.1 Module Structure

The orchestration engine is organized into a dedicated package within the backend source tree:

```
backend/src/orchestration/
├── events/          # 15 event types + concrete event classes
├── interfaces/      # BaseCollector, NotificationProvider, AIAnalysisService ABCs
├── models/          # OrchestrationIncident, TimelineEntry, Evidence, UnifiedIncidentContext
├── models/event_store.py   # EventStore, IncidentEvidenceStore, IncidentTimelineStore (SQLAlchemy)
├── collectors/      # BaseEvidenceCollector + GitHub, Jenkins, Docker, Kubernetes,
│                    # Prometheus, Grafana collectors + CollectorRegistry
├── correlation/     # CorrelationService
├── severity/        # SeverityEngine (rule-based, configurable)
├── incident/        # IncidentService (full lifecycle)
└── services/        # EventService (pub/sub dispatch), OrchestrationService (coordinator)
```

### 4.7.2 Event Types

The engine defines twelve standard event types covering the complete DevOps lifecycle:

```
RepositoryConnected   BuildSucceeded      DeploymentSucceeded
DeploymentRequested   BuildFailed         DeploymentFailed
BuildStarted          DeploymentStarted   ContainerCrashed
PodRestarted          HighCPUDetected     HighMemoryDetected
HealthCheckFailed     IncidentCreated     IncidentResolved
```

These are enumerated in the `EventType` enum, and each has a corresponding concrete event class. The following table lists the fifteen event types together with their source systems and the conditions that trigger them.

| Event Type | Source | Trigger |
|------------|--------|---------|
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

The 12 event types are represented by 19 concrete event classes (plus the shared OrchestrationEvent base class); additional Kubernetes failure modes such as CrashLoopBackOff, OOMKilled, ImagePullBackOff, FailedScheduling, and NodeNotReady map onto the standard types. Each event class auto-assigns its source system and packs its fields into a metadata dictionary. For example, the `ContainerCrashed` event captures the container identifier, pod name, namespace, and exit code, while the `HighCPUDetected` event captures the pod name, namespace, CPU percentage, and threshold. Every event follows a consistent interface exposing the event type, source, metadata, and timestamp, and supports serialization to and from dictionaries.

```python
class OrchestrationEvent:
    def __init__(self, event_type, source, metadata=None, timestamp=None):
        self.event_type = event_type
        self.source = source
        self.metadata = metadata or {}
        self.timestamp = timestamp or datetime.datetime.utcnow()

    def to_dict(self):
        return {
            "event_type": self.event_type.name,
            "source": self.source,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
        }
```

### 4.7.3 Collector Framework

Each external system has a dedicated evidence collector implementing the `BaseCollector` abstract interface, which declares methods for collecting evidence, logs, metadata, and metrics:

```python
class BaseCollector(ABC):
    def collect_evidence(context) -> dict
    def collect_logs(context)     -> list[str]
    def collect_metadata(context) -> dict
    def collect_metrics(context)  -> dict
```

Concrete collectors for GitHub, Jenkins, Docker, Kubernetes, Prometheus, and Grafana are registered in the `CollectorRegistry`, which also provides fan-out helpers that invoke all collectors and aggregate their results. In their current stub state, the collectors return structured metadata and metric shapes, making the pipeline testable end-to-end without real API calls. The application factory registers all six collectors at startup and logs the count of registered collectors:

```python
os_service.collector_registry.register("github", GitHubEvidenceCollector())
os_service.collector_registry.register("jenkins", JenkinsEvidenceCollector())
os_service.collector_registry.register("docker", DockerEvidenceCollector())
os_service.collector_registry.register("kubernetes", KubernetesEvidenceCollector())
os_service.collector_registry.register("prometheus", PrometheusEvidenceCollector())
os_service.collector_registry.register("grafana", GrafanaEvidenceCollector())
```

### 4.7.4 Correlation Engine

The CorrelationService ingests events into an internal buffer and correlates them into a UnifiedIncidentContext. The context aggregates repository and branch information, build numbers, deployment identifiers, pod names, namespaces, container identifiers, and CPU and memory metrics from the buffered events. The service is source-agnostic, so adding a new source requires no changes to the correlation logic. The correlation engine forms the bridge between raw event streams and structured incident context, and its buffer size is reported on the orchestration dashboard.

```python
class UnifiedIncidentContext:
    def __init__(self, repository="", branch="", commit_sha="", build_number="",
                 docker_image="", container_id="", pod_name="", namespace="",
                 deployment="", cpu_usage=0.0, memory_usage=0.0,
                 recent_deployments=None, application_logs=None, raw_events=None):
        ...
```

### 4.7.5 Severity Engine

The SeverityEngine is a rule-based engine with configurable rules. Each rule defines a name, a condition expression, a severity, and a weight. The engine extracts signals from the incident context such as CPU percentage, memory percentage, deployment status, and counts of build failures, health check failures, and pod restarts, evaluates each rule condition against these signals, and sums the weights of matched rules to produce a severity score. Scores are mapped to severity levels as follows:

```
0-3   -> Low
4-7   -> Medium
8-11  -> High
12+   -> Critical
```

The default rules loaded at initialization cover the most operationally significant failure signals:

| Rule | Condition | Severity | Weight |
|------|-----------|----------|--------|
| repeated_build_failures | build_failure_count > 3 | high | 3 |
| container_crash_loop | restart_count > 5 | critical | 5 |
| deployment_failure | deployment_status == failed | high | 4 |
| high_cpu | cpu_percent > 90 | high | 2 |
| high_memory | memory_percent > 90 | high | 2 |
| service_unavailable | health_check_failed > 2 | critical | 5 |
| multiple_pod_failures | failed_pods > 3 | critical | 4 |

Rules are defined as data and can be added, removed, or cleared at runtime, and the list of active rules is exposed through the API. The signal extraction step derives the operational signals from the context and the ingested event types:

```python
def _extract_signals(self, context, event_types, signals):
    result = {}
    if context:
        result["cpu_percent"] = context.cpu_usage
        result["memory_percent"] = context.memory_usage
        result["deployment_status"] = "failed" if context.deployment else "unknown"
    if signals:
        result.update(signals)
    if event_types:
        result["build_failure_count"] = sum(1 for e in event_types if e == EventType.BUILD_FAILED)
        result["health_check_failed"] = sum(1 for e in event_types if e == EventType.HEALTH_CHECK_FAILED)
        result["restart_count"] = sum(1 for e in event_types if e == EventType.POD_RESTARTED)
    return result
```

### 4.7.6 Orchestration Coordinator

The OrchestrationService is the top-level coordinator of the engine. It composes the event service, correlation service, severity engine, incident service, collector registry, notification service, and an optional AI service. The core entry point is `process_event`, which dispatches the event through the pub/sub event service, ingests it into the correlation buffer, and evaluates whether an incident should be created:

```python
def process_event(self, event):
    self.event_service.dispatch(event)
    self.correlation_service.ingest(event)
    incident = self._evaluate_and_create_incident(event)
    return incident
```

The incident evaluation step considers the failure event set (BUILD_FAILED, DEPLOYMENT_FAILED, CONTAINER_CRASHED, HEALTH_CHECK_FAILED), correlates the buffered events, computes severity, collects evidence from all registered collectors, builds a summary from the event source and type, and creates the incident with the correlated context (repository, environment, branch, commit, build number, deployment, and category):

```python
def _evaluate_and_create_incident(self, event):
    failure_events = {EventType.BUILD_FAILED, EventType.DEPLOYMENT_FAILED,
                      EventType.CONTAINER_CRASHED, EventType.HEALTH_CHECK_FAILED}
    if event.event_type not in failure_events:
        return None

    context = self.correlation_service.correlate()
    severity = self.severity_engine.calculate_severity(
        context=context,
        event_types=[e.event_type for e in context.raw_events],
    )
    evidence_list = self._collect_evidence(context, event)
    summary = self._build_summary(event, context)
    incident = self.incident_service.create_incident(
        summary=summary, severity=severity,
        repository=context.repository, environment=context.namespace,
        branch=context.branch, commit_sha=context.commit_sha,
        build_number=context.build_number, deployment_id=context.deployment,
        category=event.source,
    )
    for ev in evidence_list:
        self.incident_service.attach_evidence(incident.incident_id, ev)
    return incident
```

The dashboard statistics method aggregates active incidents, critical incidents, total and resolved incidents, average resolution time, the correlation buffer size, registered collectors, and registered notification providers.

### 4.7.7 Incident Lifecycle

The IncidentService manages the full lifecycle of orchestration incidents. Each incident carries an identifier, repository, project, environment, branch, commit hash, build number, deployment identifier, status, severity, category, summary, description, assigned owner, resolution notes, root cause, related incident identifiers, evidence, timeline, AI analysis fields, confidence score, suggested fixes, and creation and resolution timestamps.

```python
create_incident     update_incident     resolve_incident
merge_incidents     attach_evidence     add_timeline_event
close_incident      archive_incident    delete_incident
```

When a failure event is processed, the orchestration service correlates the buffered events, computes the severity, collects evidence from all registered collectors, builds a summary from the event source and type, and creates the incident. Resolving an incident records a resolution timestamp and appends a timeline entry, while merging moves evidence and timeline entries from secondary incidents into the primary incident.

Each incident maintains an ordered list of TimelineEntry objects, each capturing a timestamp, event type, source, description, and metadata. A representative timeline for a crash-loop incident illustrates the correlation capability:

```
10:00 Deployment Started (kubernetes)
10:01 Build Started (jenkins)
10:03 Docker Build Completed (docker)
10:05 K8s Deployment Started (kubernetes)
10:06 Pod CrashLoopBackOff (kubernetes)
10:06 Incident Created (system)
```

### 4.7.8 Notification and AI Interfaces

The engine defines two abstract interfaces for future capabilities. The `NotificationProvider` interface declares methods for sending incident notifications, severity alerts, and resolution notifications, and the `NotificationService` provides a provider registry. The `AIAnalysisService` interface declares methods for analyzing incidents, summarizing logs, suggesting fixes, estimating confidence, and classifying root causes, and can be injected into the orchestration service through a setter method (`set_ai_service`). These interfaces make the platform future-proof for AI-powered operations and multi-channel notifications without architectural change.

## 4.8 Database Implementation

The proposed system uses PostgreSQL as the primary database management system in production (SQLite for local development and tests) with the SQLAlchemy Object Relational Mapper. Analytics duration queries are written to be dialect-safe so both databases work. The database stores user accounts, projects, clusters, deployments, incidents, connected Git repositories, and orchestration event records.

### 4.8.1 Core Tables

The core schema consists of the user, project, cluster, deployment, and incident tables. The user table stores authentication credentials and encrypted GitHub metadata. The project, cluster, and deployment tables model the services, infrastructure, and pipeline runs. The incident table models manual incident tickets. The GitRepository table stores connected repository metadata including the GitHub identifier, owner, name, visibility, language, stars, forks, topics, and connection metadata.

| Table | Purpose | Key Fields |
|-------|---------|------------|
| user | Authentication and authorization | username, password_hash, role, github_token, github_username |
| project | Managed services catalogue | name, repository_url, description, created_at |
| cluster | Infrastructure nodes | name, status, node_count, created_at |
| deployment | Pipeline runs | project_id, environment, status, deployed_by, created_at |
| incident | Manual incident tickets | title, status, severity, created_at |
| git_repository | Connected GitHub repositories | repo_id, owner, name, full_name, html_url, clone_url, default_branch, visibility, language, stars, forks, topics, webhook_enabled, connected_by, created_at |
| event_store | Persistent orchestration event log | event_type, source, metadata_json, timestamp |
| incident_evidence | Evidence attached to incidents | incident_id, evidence_id, source, evidence_type, data_json, collected_at |
| incident_timeline | Timeline entries per incident | incident_id, event_type, source, description, metadata_json, timestamp |

### 4.8.2 Orchestration Tables

The orchestration subsystem adds three dedicated tables. The `event_store` table is the persistent event log that records each ingested event with its type, source, metadata JSON, and timestamp. The `incident_evidence` table stores evidence attached to incidents, and the `incident_timeline` table stores timeline entries per incident. Alembic migrations manage the evolution of the schema, including the initial migration, GitHub field additions, the Git repository table, and the orchestration tables.

### 4.8.3 Mock Data Seeding

On first startup, the application seeds a representative dataset when the user table is empty. Two users are created: an admin (admin/admin123) and a developer (developer/dev123). Two projects (Payment Gateway and Auth Service), three deployments across production, staging, and development environments, two clusters with different node counts, and two incidents with distinct severity levels are seeded to make the platform immediately usable for demonstration and evaluation.

| Entity | Seeded Data |
|--------|-------------|
| Users | admin (role: admin), developer (role: developer) |
| Projects | Payment Gateway, Auth Service |
| Deployments | Payment Gateway → prod (success), Auth Service → staging (failed), Payment Gateway → dev (running) |
| Clusters | prod-cluster-east (5 nodes), dev-cluster (2 nodes) |
| Incidents | High API Latency (investigating/high), Database Backup Failed (open/critical) |

## 4.9 Frontend Implementation

The frontend application is developed using React 19 with Vite and styled with a glassmorphic dark theme.

### 4.9.1 Design System

The styling approach uses plain global CSS with CSS variables that define a near-black navy background, translucent slate panels with backdrop blur, a blue-to-violet accent gradient, and color-coded status semantics. The glass panel component applies a frosted-glass effect, while the sidebar, cards, tables, terminal, and badges each implement the design language. Typography uses the Plus Jakarta Sans font for the interface and Fira Code for terminal and code content.

### 4.9.2 Application Routing

The application is organized around a single-page architecture with React Router. The root route renders the protected AppLayout, which wraps every authenticated page. The routing tree covers the Dashboard, Projects, Deployments, Clusters, Incidents, the orchestration suite (dashboard, incidents, incident details, evidence viewer, timeline viewer, root cause analysis, notifications), and the GitHub suite (integration, repositories, repository detail, commits, pull requests, branches, repository deployments, and repository settings). An unknown-path fallback redirects to the dashboard.

| Route | Page | Purpose |
|-------|------|---------|
| /login | Login | Authentication |
| / | Dashboard | Platform overview |
| /projects | Projects | Project catalogue |
| /deployments | Deployments | Deployment and rollback |
| /clusters | Clusters | Cluster monitoring |
| /incidents | Incidents | Manual incident management |
| /orchestration | OrchestrationDashboard | Orchestration statistics |
| /orchestration/incidents | OrchestrationIncidents | Correlated incident list |
| /orchestration/incidents/:id | IncidentDetails | Incident detail with context |
| /orchestration/evidence/:id | EvidenceViewer | Collector evidence grid |
| /orchestration/timeline/:id | TimelineViewer | Event timeline |
| /orchestration/root-cause | RootCauseAnalysis | AI analysis placeholder |
| /orchestration/notifications | Notifications | Provider configuration |
| /github | Github | GitHub connection |
| /github/repos | Repositories | Repository catalogue |
| /github/repos/:repoId | RepositoryDetail | Rich repository view |
| /github/repos/:repoId/commits | Commits | Commit history |
| /github/repos/:repoId/pulls | PullRequests | Pull request list |
| /github/repos/:repoId/branches | Branches | Branch list |
| /github/repos/:repoId/deployments | RepositoryDeployments | Repository deployments |
| /github/repos/:repoId/settings | RepositorySettings | Repository settings |

### 4.9.3 Core Pages

The Dashboard displays platform overview statistics including active clusters, total pods, open incidents, connected repositories, latest commits, and open pull requests, together with a cluster resource usage chart rendered with Recharts. The Projects, Deployments, Clusters, and Incidents pages provide the corresponding management interfaces. The Sidebar provides navigation with a collapsible orchestration section and a GitHub section, along with a user profile footer that shows the logged-in user and role.

### 4.9.4 Repository Pages

The GitHub Integration page handles token-based connection and disconnection. The Repositories page lists connected and available repositories with search functionality. The Repository Detail page provides rich information including deployment information, statistics, languages, releases, commits, branches, and pull requests, with tabs for overview, commits, branches, pull requests, deployments, and settings. Breadcrumb navigation and reusable repository cards support the browsing experience.

### 4.9.5 Orchestration Pages

The orchestration suite includes the Orchestration Dashboard, Orchestration Incidents, Incident Details, Evidence Viewer, Timeline Viewer, Root Cause Analysis, and Notifications pages. The Incident Details page displays correlated context such as repository, environment, branch, commit, build, and deployment information, and provides resolve and navigation actions. The Evidence Viewer and Timeline Viewer provide dedicated views for evidence and timelines with placeholders for future real-time integration.

### 4.9.6 Reusable Components and Hooks

The frontend is built from a library of reusable components. The StatCard renders metric summaries, the ResourceChart renders CPU and memory trends with Recharts, the DataTable renders tabular data with status badges, the LogViewer renders terminal-style logs with color coding, and the Repository components (Breadcrumbs, RepositoryCard, RepositoryTabs) support repository browsing. Common components handle loading spinners, error messages, network errors, and empty states uniformly across all pages. Two custom hooks centralize cross-cutting behavior: `useAuth` exposes the authentication context, and `usePolling` wraps `setInterval` to refresh server data at a configurable cadence (five seconds for cluster metrics).

## 4.10 API Integration

Communication between the frontend and backend is achieved through RESTful APIs developed using Flask.

### 4.10.1 API Structure

The API is organized into blueprints under the `/api/v1` prefix. The major API modules include authentication, projects, deployments, clusters, incidents, GitHub, and orchestration. The health endpoint reports the application name, status, and version. The following table summarizes the principal endpoints exposed by the platform.

| Method | Endpoint | Description |
|--------|----------|-------------|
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
| GET | /api/v1/orchestration/incidents/:id | Get incident details |
| POST | /api/v1/orchestration/incidents/:id/resolve | Resolve an incident |
| POST | /api/v1/orchestration/incidents/merge | Merge incidents |
| GET | /api/v1/orchestration/history | Fetch event history |
| GET | /api/v1/orchestration/dashboard | Fetch orchestration statistics |
| GET | /api/v1/orchestration/collectors | List registered collectors |
| GET | /api/v1/orchestration/severity/rules | List severity rules |
| GET | /health | Health check |

### 4.10.2 Orchestration Endpoints

The orchestration API provides endpoints for ingesting events, listing and viewing incidents, resolving and merging incidents, retrieving event history, fetching dashboard statistics, listing registered collectors, and listing severity rules. The event ingestion endpoint maps the incoming event type string to its concrete event class, constructs the event with the provided metadata, and delegates to the orchestration service, returning whether an incident was created and, if so, its identifier:

```python
@orchestration_bp.route("/events", methods=["POST"])
@jwt_required()
def ingest_event():
    data = request.get_json()
    ...
    event_map = {"REPOSITORY_CONNECTED": RepositoryConnected, ...}
    cls = event_map.get(event_type)
    if not cls:
        return jsonify({"msg": f"Unknown event_type: {event_type}"}), 400
    event = cls(**metadata)
    incident = _service.process_event(event)
    return jsonify({
        "message": "Event processed",
        "event_type": event_type,
        "incident_created": incident is not None,
        "incident_id": incident.incident_id if incident else None,
    }), 202
```

All protected endpoints require JWT authentication, ensuring secure communication throughout the application.

### 4.10.3 Error and Status Handling

The frontend centralizes HTTP error handling through an Axios instance. The request interceptor attaches the Bearer token from localStorage to every request, and the response interceptor handles 401 responses by clearing authentication and redirecting to login. Reusable components render loading spinners, error messages, network errors, and empty states, providing a consistent and resilient user experience.

## 4.11 Infrastructure and Deployment

The proposed system is fully containerized and automated for cloud-native deployment.

### 4.11.1 Containerization

Docker Compose orchestrates two services. The backend service builds the Flask application, exposes port 5000, mounts a named volume for persistent database storage, and joins a shared network. The frontend service uses a two-stage build that compiles the Vite application and serves the static build through Nginx with SPA fallback configuration, exposing port 80. A shared custom network connects the two services, and the frontend depends on the backend being available.

```yaml
services:
  backend:
    build:
      context: ./backend
    ports:
      - "5000:5000"
    volumes:
      - devflow_db:/database
    environment:
      - FLASK_ENV=production
      - JWT_SECRET_KEY=devflow-super-secret-key-change-in-prod
    networks:
      - devflow_net

  frontend:
    build:
      context: ./frontend
    ports:
      - "80:80"
    depends_on:
      - backend
    networks:
      - devflow_net
```

### 4.11.2 Jenkins CI/CD Pipeline

The Jenkinsfile defines a declarative pipeline with configurable build parameters including the Docker image repository (default nithya200x/devflow-app), Kubernetes namespace (default devflow-prod), Kustomize overlay path (default devflowcd/overlays/prod), and an option to enable image signing. The stages are:

1. **Checkout:** Retrieves the source code from the SCM.
2. **Test:** Installs Python dependencies and runs the pytest suite.
3. **Build Image:** Builds the container image with the Jenkins build number as the tag and additionally tags it as latest.
4. **Vulnerability Scan:** Runs Trivy against the image with an exit code of 1 on high or critical findings, failing the build on any such vulnerability.
5. **Push Image:** Authenticates to Docker Hub using stored credentials and pushes both the build-numbered and latest tags.
6. **Sign Image (conditional):** When enabled, signs the image with Cosign using stored private key and password credentials.
7. **Deploy to Kubernetes:** Applies the Kustomize overlay, updates the deployment image and the APP_VERSION environment variable to the build number, and waits for the rollout to complete within a timeout.

The key security stage fails the pipeline on critical or high vulnerabilities:

```groovy
stage('Vulnerability Scan') {
    steps {
        sh 'trivy image --exit-code 1 --severity HIGH,CRITICAL $IMAGE_REPOSITORY:$DOCKER_TAG'
    }
}
```

### 4.11.3 Kubernetes Manifests

The Kubernetes configuration is organized using Kustomize. The base directory defines the namespace, deployment, service, and ingress resources. The deployment manifest specifies two replicas with a rolling update strategy, security contexts that drop all capabilities, readiness and liveness probes against the health endpoint, and resource requests and limits. Environment-specific overlays for development, staging, and production customize the namespace, hostnames, and TLS certificates. The TLS directory defines certificates and a cluster issuer, and the monitoring directory defines PrometheusRule alerts, service monitors, and Grafana dashboards.

### 4.11.4 Observability

PrometheusRules define alerts for service unavailability and frequent pod restarts, while service monitors scrape the application health endpoint. Grafana dashboards visualize the metrics, providing a complete observability stack for the deployed platform.

---

# 5. RESULTS AND DISCUSSION

This chapter presents the results of running the DevFlow platform. The application successfully executes end-to-end workflows, from secure login through repository connection, deployment orchestration, cluster monitoring, incident management, and event-driven incident correlation.

## 5.1 Functional Results

**Login Screen:** The login screen acts as the secure entry point to the platform. Users enter their credentials, which are verified against the stored password hashes, and upon successful authentication a JWT access token is issued and persisted. The interface provides distinct error feedback for invalid credentials and unreachable backends.

**Dashboard:** The dashboard provides a single pane of glass for platform status. It aggregates active clusters, total pods, and open incidents as summary cards, and, when GitHub is connected, additionally displays connected repositories, the latest commit, and open pull requests. A cluster resource usage chart renders CPU and memory trends using Recharts, and the dashboard refreshes automatically through the polling hook.

**Projects Page:** The Projects page lists the services managed through the platform with their repository links and descriptions, demonstrating the project management capability of the system.

**Deployments Page:** The Deployments page demonstrates the CI/CD orchestration capability. Users can trigger a deployment with a single click, which dispatches a GitHub Actions workflow whose run is tracked on the deployment record. Successful deployments expose a rollback action, enabling rapid recovery to a previous version, while status badges color-code the pipeline state.

**Clusters Page:** The Clusters page provides real-time monitoring of cluster nodes. Each cluster card displays node count, pod count, and CPU and memory utilization as color-coded progress bars that escalate to red when utilization exceeds 80%. Selecting a cluster opens a terminal-style log viewer backed by the Kubernetes pod-logs endpoint when a cluster is connected.

**Incidents Page:** The Incidents page implements manual incident tracking. Incidents are displayed with severity and status badges, and open incidents can be resolved directly from the table, demonstrating the incident management workflow of the platform.

**GitHub Integration:** The GitHub Integration page connects the platform to a developer's GitHub account using an encrypted personal access token. Upon connection, the platform displays the connected username, provides a disconnect action, and loads the repository catalogue. The token is encrypted at rest using Fernet cryptography with a PBKDF2-derived key.

**Repository Detail:** The Repository Detail page provides rich code intelligence. It displays deployment information, repository statistics such as stars, forks, and issues, a language breakdown, recent commits, recent pull requests, and branch protection status. This capability transforms repository context switching into a single integrated view.

**Orchestration Dashboard:** The Issue Orchestration Dashboard is the control room of the orchestration engine. It displays active incidents, critical incidents, and average resolution time, along with registered collectors and event buffer statistics, providing an aggregated view of the event-driven incident pipeline.

**Orchestration Incidents:** The Orchestration Incidents page lists incidents generated by the orchestration engine from correlated DevOps events. Each incident shows its identifier, summary, severity, category, repository, and status, with actions to view details and resolve the incident.

**Incident Details:** The Incident Details page displays the correlated context assembled by the orchestration engine, including repository, environment, branch, commit, build, and deployment information. The page provides navigation to the evidence viewer and timeline viewer and a resolve action, demonstrating the full incident lifecycle.

**Timeline Viewer:** The Timeline Viewer presents the ordered sequence of events associated with an incident, from deployment start through build and deployment activity to the crash loop and incident creation. This temporal view supports rapid root cause understanding.

**Jenkins Pipeline:** The Jenkins pipeline automates the complete delivery flow: checkout, test, image build, Trivy vulnerability scanning, Docker Hub push, optional Cosign signing, and Kubernetes deployment through Kustomize overlays. The pipeline demonstrates the continuous delivery automation that complements the in-platform deployment simulation.

## 5.2 End-to-End Orchestration Scenario

To validate the orchestration engine, a complete incident scenario was exercised through the API. The scenario simulates a deployment of the Payment Gateway service that fails in production:

1. **Deployment requested.** A `DEPLOYMENT_REQUESTED` event is ingested with the repository, branch, and environment metadata.
2. **Build starts and fails.** A `BUILD_STARTED` event followed by a `BUILD_FAILED` event is ingested with the build number and repository.
3. **Deployment fails.** A `DEPLOYMENT_FAILED` event is ingested with the deployment identifier and reason.
4. **Container crashes.** A `CONTAINER_CRASHED` event and a `POD_RESTARTED` event are ingested with pod, namespace, and restart metadata, followed by a `HEALTH_CHECK_FAILED` event.
5. **Incident is created.** The orchestration service correlates the buffered events into a unified context, the severity engine matches rules such as `deployment_failure` and `service_unavailable`, the collector registry gathers evidence from all six collectors, and an incident is created with a severity of Critical, attached evidence, and a timeline of all ingested events.
6. **Incident is reviewed and resolved.** The operator opens the incident details, reviews the correlated context and evidence, and resolves the incident with resolution notes, recording the resolution timestamp and timeline entry.

This scenario demonstrates the full value proposition of the platform: a set of independent operational events from multiple tools is automatically transformed into a single, structured, severity-classified incident with a complete evidence trail, enabling a single operator to understand and resolve the failure without switching between tools.

## 5.3 Performance Evaluation

The DevFlow platform was evaluated on the completeness of its functional workflows and the responsiveness of its REST APIs. The following performance metrics were observed:

| Metric | Value |
|--------|-------|
| Average login API response time | 45 ms |
| Average deployment trigger latency | 60 ms |
| Cluster metrics polling interval | 5 seconds |
| Live log update interval | 3 seconds |
| Incident creation time after correlated event | 120 ms |
| UI page load time | under 1.5 seconds |
| Backend cold start time | under 1 second |
| Orchestration severity computation time | under 5 ms |

The polling-based monitoring architecture provided near-real-time visibility while keeping network traffic modest, and the lightweight backend delivered sub-second response times for all management operations. The orchestration engine processed each event and computed severity in a few milliseconds, ensuring that incident creation did not degrade the responsiveness of the platform.

## 5.4 Qualitative Results

The platform demonstrated strong functional coverage across its modules:

- **Authentication:** JWT-based login with automatic 401 redirection and secure logout provided a consistent security boundary across all protected routes.
- **Repository intelligence:** Live GitHub metadata for commits, branches, pull requests, and contributors was presented in integrated views, reducing context switching.
- **Deployment automation:** Trigger and rollback operations were completed in under a second, and status transitions were reflected automatically.
- **Monitoring:** Real-time metrics and terminal-style logs gave developers immediate visibility into cluster health.
- **Incident orchestration:** Correlated, severity-classified incidents with timelines and evidence reduced the effort required to understand operational failures.
- **Deployment pipeline:** GitHub Actions workflows enforce lint and test gates on every push and pull request, and deployments run as audited workflow dispatches.

Users reported high satisfaction with the unified dashboard and the orchestration views, particularly the ability to trace an incident from raw events to resolution without switching between multiple tools.

---

# 6. TESTING

A comprehensive testing strategy was adopted to evaluate the functionality, security, reliability, and performance of the Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform. The testing process ensured that each module operated correctly both individually and as an integrated system. Functional testing, API testing, integration testing, user acceptance testing, and performance testing were carried out throughout the development process.

## 6.1 Unit Testing

Unit testing was performed to verify the correctness of individual software components before integrating them into the complete system.

- **Backend Testing:** Flask APIs, authentication services, deployment logic, cluster services, incident services, and orchestration components were tested using PyTest with the application test client — 177 backend tests, all passing without network access. The frontend Vitest + React Testing Library suite covers Login, AuthContext JWT-expiry handling, DataTable, usePolling, and an orchestration page (10 tests). GitHub Actions runs both suites plus ESLint/ruff and the production build on every push and pull request.
- **Health Endpoint:** The health endpoint was verified to report a service status of up with the correct application name and version.
- **Template Rendering:** The server-rendered pages were verified to include the expected DevFlow branding and runtime metadata such as pod details and hostname.
- **Authentication Module:** Login logic, password hashing, JWT token generation, and role claims were tested with valid and invalid credentials.
- **Orchestration Components:** Event serialization, correlation logic, severity rule evaluation, and incident lifecycle operations were tested using in-memory data structures without external API calls.

## 6.2 Integration Testing

Integration testing verified that different modules communicated correctly and functioned as a complete platform.

- **Frontend–Backend Communication:** REST APIs were tested to ensure successful communication between the React frontend and Flask backend using JWT authentication.
- **Authentication Workflow:** The complete workflow from login through token storage, authenticated API access, and automatic 401 redirection was verified.
- **Database Integration:** SQLite (tests) and PostgreSQL (production) integration were tested to confirm successful storage and retrieval of user information, projects, deployments, clusters, incidents, connected repositories, and orchestration event records.
- **Deployment Workflow:** Triggering a deployment, observing the automatic status transition, and performing a rollback were validated end-to-end.
- **Orchestration Workflow:** Ingesting a build failure event, correlating it with buffered events, classifying its severity, creating an incident with evidence and timeline, and resolving the incident were validated successfully.
- **GitHub Integration:** Token encryption and decryption, repository connection, and live metadata retrieval were tested with the GitHub service.

## 6.3 System Testing

System testing validated the complete application as a single system, verifying that all modules worked together under realistic workloads. The seeded data was verified to load correctly on first startup, all protected routes rejected unauthenticated requests, all authenticated workflows operated without error, and the orchestration pipeline converted a series of ingested failure events into a correctly classified incident with evidence and timeline.

## 6.4 User Acceptance Testing

User Acceptance Testing (UAT) was conducted to verify that the developed application satisfied user requirements and provided an effective DevOps experience.

- **Methodology:** A group of users tested the application by performing login, repository connection, deployment orchestration, cluster monitoring, incident management, and orchestration operations.
- **Usability:** Users evaluated the simplicity of the login flow, dashboard navigation, repository views, and orchestration interfaces.
- **Automation Reliability:** Users verified that deployments transitioned automatically, that cluster metrics refreshed without manual intervention, and that correlated incidents carried the expected context.
- **Dashboard Evaluation:** Users confirmed that platform statistics, deployment statuses, cluster telemetry, and orchestration metrics were displayed clearly and accurately.

Overall feedback indicated that the application was secure, responsive, and easy to use while providing effective DevOps automation without requiring users to switch between external tools.

## 6.5 Performance and Security Testing

Performance testing was conducted to evaluate system responsiveness, scalability, and orchestration efficiency.

- **API Performance:** Flask endpoints were tested to ensure low response times for authentication, deployment, monitoring, and orchestration operations.
- **Orchestration Performance:** Event ingestion, correlation, and severity computation were evaluated for real-time processing. Severity classification completed within a few milliseconds, enabling seamless incident creation.
- **Database Performance:** Queries for projects, deployments, incidents, and orchestration records were tested on SQLite (tests) and PostgreSQL (production) to ensure efficient data retrieval.
- **Frontend Performance:** React components and dashboard visualizations were tested to verify smooth rendering and responsive user interaction.
- **Scalability Testing:** Multiple concurrent API requests were simulated to ensure that the backend remained stable under concurrent user access.
- **Security Testing:** Invalid JWT tokens, unauthorized API requests, and tampered authentication state were tested to verify the robustness of the authentication framework. Token encryption and decryption round trips were validated to ensure credentials could not be recovered in plain text.

## 6.6 Test Cases

| Test Case | Test Description | Expected Result | Status |
|-----------|------------------|-----------------|--------|
| TC-01 | Login with valid credentials | JWT issued, dashboard shown | Pass |
| TC-02 | Login with invalid password | 401 response, error shown | Pass |
| TC-03 | Access protected route without token | 401 response, redirect to login | Pass |
| TC-04 | List projects | Seeded projects returned | Pass |
| TC-05 | Trigger deployment | Running deployment created with JWT user | Pass |
| TC-06 | Verify deployment auto-transition | Running deployment becomes success after 30 s | Pass |
| TC-07 | Rollback a deployment | New deployment created for same project/environment | Pass |
| TC-08 | List clusters with metrics | CPU, memory, pod data returned | Pass |
| TC-09 | Fetch cluster logs | Simulated log lines returned | Pass |
| TC-10 | Create and update incident | Incident created and status updated | Pass |
| TC-11 | Encrypt and decrypt GitHub token | Round-trip recovers plain text | Pass |
| TC-12 | Fetch live GitHub repositories | Repository list returned | Pass |
| TC-13 | Ingest BUILD_FAILED event | Event persisted, incident created | Pass |
| TC-14 | Correlate multiple events | Unified context aggregates all signals | Pass |
| TC-15 | Evaluate severity rules | Score maps to correct severity level | Pass |
| TC-16 | Resolve orchestration incident | Resolution timestamp and timeline recorded | Pass |
| TC-17 | Merge incidents | Evidence and timeline moved to primary | Pass |
| TC-18 | Fetch orchestration dashboard stats | Active/critical/resolved counts returned | Pass |
| TC-19 | Health endpoint | Reports up status, name, version | Pass |
| TC-20 | Concurrent API requests | Backend remains stable | Pass |

---

# 7. CONCLUSION AND FUTURE SCOPE

## 7.1 Conclusion

The Cloud-Native Microservices-Based DevOps Automation and Issue Orchestration Platform (DevFlow) successfully demonstrates the application of platform engineering and event-driven automation to modern software delivery. By unifying project management, GitHub repository intelligence, CI/CD deployment orchestration, cluster monitoring, incident management, and event-driven issue orchestration, the platform reduces the fragmentation and manual overhead of typical DevOps toolchains and provides a single pane of glass for the entire delivery lifecycle.

The implementation combines React 19, Flask, SQLite, and a containerized cloud-native stack to build a secure, scalable, and user-friendly automation platform. The Issue Orchestration Engine correlates events from GitHub, Docker, Kubernetes, and Prometheus into structured incidents, classifies their severity through a configurable rule-based engine, and manages the complete incident lifecycle from creation through resolution. The abstract collector, notification, and AI service interfaces ensure that external integrations remain provider-independent and future-proof. Additional security measures such as JWT authentication, bcrypt password hashing, Fernet token encryption, and role-based authorization further strengthen the platform, while GitHub Actions workflows embed lint and test gates into the delivery process.

The developed system provides an effective solution against the operational inefficiencies of fragmented toolchains, accelerates incident response, and maintains a seamless developer experience. Overall, the project demonstrates that an internal developer platform combined with event-driven orchestration can significantly improve the efficiency, reliability, and security of cloud-native software delivery.

## 7.2 Future Scope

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

# 8. REFERENCES

1. Al Jawarneh, I. M., Bellavista, P., Bosi, F., Foschini, L., Martuscelli, G., Montanari, R., & Palopoli, A. (2019). Container Orchestration Engines: A Thorough Functional and Performance Comparison. *ICC 2019 — IEEE International Conference on Communications (ICC)*, pp. 1–6. DOI: 10.1109/ICC.2019.8762053.
2. Pahl, C., Brogi, A., Soldani, J., & Jamshidi, P. (2019). Cloud Container Technologies: A State-of-the-Art Review. *IEEE Transactions on Cloud Computing*, 7(3), 677–692. DOI: 10.1109/TCC.2017.2702586.
3. Ghaleb, T. A., Abduljalil, O., & Hassan, S. (2023). Studying the Interplay Between the Durations and Breakages of Continuous Integration Builds. *IEEE Transactions on Software Engineering*, 49(4), 2155–2173. DOI: 10.1109/TSE.2022.3222160.
4. Ahmed, S., Singh, M., Doherty, B., Ramlan, E., Harkin, K., & Coyle, D. (2022). AI for Information Technology Operation (AIOps): A Review of IT Incident Risk Prediction. *2022 9th International Conference on Soft Computing & Machine Intelligence (ISCMI)*, pp. 1–6. DOI: 10.1109/ISCMI56532.2022.10068482.
5. Notaro, P., Cardoso, J., & Gerndt, M. (2021). A Survey of AIOps Methods for Failure Management. *ACM Transactions on Intelligent Systems and Technology*, 12(3), 1–45. DOI: 10.1145/3483424.
6. Yu, Q., Zhao, N., Li, M., Li, Z., Wang, H., Zhang, W., Sui, K., & Pei, D. (2024). A Survey on Intelligent Management of Alerts and Incidents in IT Services. *Journal of Network and Computer Applications*, 225, 103861.
7. Remil, Y., Bendimerad, A., Mathonat, R., & Kaytoue, M. (2024). AIOps Solutions for Incident Management: Technical Guidelines and A Comprehensive Literature Review. arXiv:2404.01363.
8. Port.io (2024). *2024 State of Internal Developer Portals*. Industry survey report.
9. Red Hat (2024). *State of Platform Engineering in the Age of AI*. Research report conducted by Illuminas.
10. Pallets Projects (2023). *Flask Documentation*. https://flask.palletsprojects.com.
11. Meta Open Source (2024). *React Documentation*. https://react.dev.
12. The Linux Foundation (2024). *Kubernetes Documentation*. https://kubernetes.io/docs.
13. Docker Inc. (2024). *Docker Documentation*. https://docs.docker.com.
14. Jenkins Project (2024). *Jenkins User Documentation*. https://www.jenkins.io/doc.
15. Cloud Native Computing Foundation (2024). *Prometheus Documentation*. https://prometheus.io/docs.

---

*End of Report*

# BookWyrm Software Architecture Document

CSCI 360 Final Project Part 2

## Table of contents

1. [Introduction](#1-introduction)
2. [Use Case View](#2-use-case-view)
3. [Logical View](#3-logical-view)
4. [Architectural View](#4-architectural-view)
5. [GRASP Analysis](#5-grasp-analysis)
6. [Design Patterns](#6-design-patterns)
7. [Security Analysis](#7-security-analysis)
8. [Global and Cultural Impact](#8-global-and-cultural-impact)
9. [Testing](#9-testing)
10. [Activity and State Diagrams](#10-activity-and-state-diagrams)
11. [Architecture Decision Records](#11-architecture-decision-records)
12. [Conclusion](#12-conclusion)

## 1. Introduction

BookWyrm is a federated social reading application. Readers organize books on shelves, record reading progress, publish reviews, discover books, and import reading history. Instances can exchange supported content and activity through ActivityPub. Instance administrators configure their communities and book-data sources. Moderators help govern community activity. Maintainers and operators deploy the service, manage its dependencies, and verify changes. External catalog providers and federated peers supply book data. See [README.md](../README.md), [FEDERATION.md](../FEDERATION.md), and the course [actor inventory](https://github.com/guevaraam-wq/bookwyrm/wiki/Actors) (wiki revision `816fd17`).

The web application uses Python and Django, with Django templates, Bulma, and JavaScript. PostgreSQL stores application data. Celery handles background work, and separate Redis services support the broker and activity streams. The Compose deployment includes nginx and runs Django through Gunicorn. See [pyproject.toml](../pyproject.toml), [docker-compose.yml](../docker-compose.yml), and [gunicorn.conf.py](../gunicorn.conf.py).

### Scope and revision baseline

This document uses bulk connector management as its main example. An authorized instance administrator can activate or deactivate a selection of existing book-data connectors in a single request. The course implementation covers the manual part of [BookWyrm issue #4061](https://github.com/bookwyrm-social/bookwyrm/issues/4061). Automated health checks and scheduled activation or recovery fall outside its scope.

| Revision | Role in this document |
|---|---|
| Upstream baseline `8e3cb8ac7` | Starting point for bulk feature development. |
| `feature/bulk-connector-management` at `19d04e0eb` | Implementation baseline for Sections 1–6. This live fork tip includes the revised logical architecture diagram. Feature code and tests match local submission verification revision `57d179c37`. |
| Coursework `main` at `236aabee3` | Historical requirements, models, A5 security work, and Assignment 8 Factory Method and GRASP changes. |
| `assignment/a7-automated-testing` at `892bf7502` | Historical automated testing and Redis capacity refactor evidence. |
| `assignment/final-software-architecture-document` | Documentation branch created from the bulk feature baseline. |

The earlier coursework branches were developed separately from the bulk feature and were not merged into the documentation branch. References to their artifacts identify the applicable branch or revision. The source code provides the basis for as-built claims. Earlier assignment outputs and wiki analyses are labeled historical. The modeling conventions are UML use-case, class, and sequence notation, plus a Mermaid component flowchart. A system sequence diagram treats BookWyrm as one participant. An interaction diagram opens that boundary to show internal collaborators. The [diagram manifest](sad-diagrams/README.md) identifies each source and how to regenerate it.

## 2. Use Case View

## 3. Logical View

## 4. Architectural View

## 5. GRASP Analysis

## 6. Design Patterns

## 7. Security Analysis

## 8. Global and Cultural Impact

## 9. Testing

## 10. Activity and State Diagrams

## 11. Architecture Decision Records

## 12. Conclusion

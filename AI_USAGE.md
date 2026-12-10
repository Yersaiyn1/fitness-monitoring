# AI usage

| AI tool      | Used for                                                                      | What was checked or changed                                                                                                                                                                                                                |
| ------------ | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| OpenAI Codex | Drafted the BIS group report, project analysis, diagrams, and README updates. | Checked the report against the supplied template. Compared behavior claims with source files, schema, and Git history. Ran the Angular build and backend suite. Recorded the doctor-access test failures and the language and search gaps. |

This entry covers the end-term preparation session. Team members should add their earlier AI use and describe the checks or edits they personally performed.

Codex also updated the documentation for the trainer workflow after checking the current API routes, Angular language switcher, schema, and migrations. In that revision, the backend suite stopped during collection because two test modules still imported the removed doctor model.

For Week 14, Codex implemented account-backed goals, activity validation, mobile controls, and seven-day achievements. It updated the trainer-access and notification test fixtures and checked the migration SQL, API validation, account isolation, and achievement thresholds.

### 24B032044 - Member notifications and trainer access history

ChatGPT assisted with the reminder API, database migration, Angular integration, tests, debugging the local PostgreSQL timezone error, and drafting the trainer access history changes and individual report. On 27 November, I ran the local site with Alice and Bob, corrected the local connection settings, and ran 15 targeted tests and the full backend suite (46 passed, 1 skipped) on the earlier doctor-based version. The trainer-history patch was prepared with AI assistance; its current-version test and browser results must be recorded after local verification.

On 4 December, I verified Trainer Access History locally. All 4 feature-specific tests passed, and the backend suite returned 52 passed and 1 skipped. The Angular production build completed successfully. I also manually checked access logging, search, filters, and separation of member data.

### 24B030288 - Localisation, Mobile UI fixes, Drafts of readable ToDo Lists.

Github Copilot assisted with making localization changes, provided fast and deep translations into two languages.
After finding out about layering of different UI elements on small devices, it also helped to fix and move the elements around to get rid of the problems arising.
Gemini assisted with the drafts of todo lists after writing raw main todo list locally, at the end it provided the md file with instructions and detailed problems that had been found to be fixed.

### 24B032065 - Fitness monitoring and trainer coaching

ChatGPT/Codex and Claude assisted my individual contributions to the Fitness Monitoring project. I described the requested behavior, reviewed the generated changes, and gave iterative feedback on the interface and workflows. My work, recorded in commits under `akhmet-tolegen07`, covered the Angular frontend and FastAPI backend:

- Connected the frontend to the backend and added workout activity tracking, history, and analytics.
- Added member settings, profile editing, and goals-related screens and preferences.
- Implemented the administrator and trainer application flow, including administrator review of trainer applications.
- Expanded the trainer portal with connected-member progress, feedback, training plans, and tasks.
- Improved coaching plans so workout days appear as scheduled sessions for members and can be marked complete for the day.

AI assistance was used to draft and revise Angular components, API endpoints, data models, and database migrations. I checked the changes against the project requirements and reviewed the UI through local use and screenshots. The project’s Angular production build and backend compilation were checked during development. This entry does not claim that every feature received end-to-end testing.

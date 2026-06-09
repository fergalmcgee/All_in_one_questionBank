# Future Improvements

## Identity And Persistence

- Add real student accounts or secure shareable student tokens so mastery and review history follow a student across devices.
- Keep the current anonymous browser profile as a fallback for quick access on shared/classroom machines.
- Add a migration path so an anonymous profile can be claimed by a logged-in student later.

## Practice App UX

- Add a persistent left-side or top progress rail showing current topic, part number, total marks, and quick jump to previous/next items.
- Add a compact session tray of all queued groups so students can see what is left and jump between questions.
- Improve the session summary cards to show question images, answer images, student answer, mark value, and a clear next action.
- Add a focused "retry weakest topics" entry point driven by mastery rather than only random topic sessions.
- Add a proper empty state for new students with one-click starter sessions like `Weakest topic`, `Mixed 20 marks`, and `Recent mistakes`.

## Search And Navigation

- Add a sticky search bar shared across the question bank and practice views so moving between "find" and "practice" feels like one flow.
- Add keyboard shortcuts: `/` to focus search, `Enter` to reveal/save, arrow keys to move through session items.
- Add search result filters for topic, marks, paper/component, difficulty, and "has diagram".
- Let students preview a result before adding it to the session, including images and mark value.
- Add breadcrumbs or a mode switcher so users can move cleanly between `Question Bank`, `Practice`, and `Review`.

## Visual Design

- Replace the current single-panel dark layout with clearer visual hierarchy: stronger section headers, quieter secondary panels, and more separation between setup, active session, and history.
- Use a more distinctive typography pair and a lighter accent system so the app feels less like a default dashboard.
- Add card-level status color for mastery and history entries so weak areas stand out immediately without reading every line.
- Add small transitions for search results, summary cards, and mastery updates so state changes feel intentional.

## Teacher And Review Workflow

- Add a teacher review screen for recent student submissions grouped by class, topic, and question.
- Add export/download of mastery summaries for parent reports or intervention planning.
- Add flags like `teacher reviewed`, `needs follow-up`, and `reassigned` on persisted responses.

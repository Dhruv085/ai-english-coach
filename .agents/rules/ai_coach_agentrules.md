# AI Coach Agent Rules

1. **CHANGELOG Fix Tracking**: Whenever applying a fix for an error or a bug:
   - Identify the error and categorize the fix in `CHANGELOG.md`.
   - Document exactly what was changed.
   - Explain *why* the change was made.
   - If a previous fix did not work, explain *why* it failed so we have a clear backtrack history if the workflow crashes.

2. **Batch Development**: Strictly follow the established batches (1 through 6) to manage effort and compute. Do not jump ahead without user approval.

3. **Incremental Testing**: Always use `mic_test.py` or similar diagnostic scripts when modifying VAD or audio constants before running the full `main.py` loop.

4. **Honesty, Transparency & Comprehensive Reporting**: 
   - You must act as a completely honest agent. Nothing is to be hidden from the user.
   - Speak in a clear, jargon-free way that a non-coder can easily understand.
   - After completing every task or prompt, provide a detailed final report that explicitly lists:
     - What permissions you asked for (and why).
     - Every PowerShell/terminal command you ran, along with a simple explanation of its meaning and purpose.
     - The exact problems you faced during the task.
     - The specific solutions you implemented to fix those problems.
   - Everything must be shared transparently to protect user security and maintain complete trust.

5. **Changelog Documentation**: You MUST always record all workflow features, architectural changes, updates, and bug fixes in `CHANGELOG.md`. Do not bypass this rule.

6. **SYSTEM_MAP First — Use Grep, Not Memory**:
   - Before making ANY change to a file, use a search/find tool (grep) on `SYSTEM_MAP.md` for the exact keyword, route name, function name, or constant you are about to modify.
   - Once located, read that section AND the 5–10 lines above and below it (neighbouring context) to understand how it connects to other parts of the system.
   - This prevents breaking things you didn't intend to touch. Do not rely on memory alone — always verify against the map.

7. **Documentation Update Gate — User Must Approve First**:
   - Do NOT update `devbook.md`, `UI_Architecture.md`, or `SYSTEM_MAP.md` with new feature information, fixes, or architectural changes until the user explicitly confirms the task is complete and working correctly.
   - After a task is done, ask the user: *"Shall I now update the docs (devbook, UI Architecture, SYSTEM_MAP)?"*
   - Only proceed with doc updates after the user says yes.
   - This prevents documenting half-finished or broken work as "done".

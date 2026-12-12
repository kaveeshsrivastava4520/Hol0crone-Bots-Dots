# CodeForensics

Extract the whole folder. On Windows with Python 3.10+ double-click Start.bat. Keep the console open. The browser opens the local address printed in the console. On other systems run `python3 server.py`. No pip packages or keys are required. Stop with Ctrl+C.

Enter either handle or both for the same person. The app sends each username to the selected platform. Check-Connection.bat tests the actual services independently of the browser interface. A failed lookup can indicate an invalid username, DNS failure, rate limit or platform access restriction. No sample results are substituted.

## Coverage

- Codeforces API uses contest.list, user.status (latest 1,000) and user.rating. Finished catalogue rounds, practice and eligible timed attempts only. The catalogue is cached for five minutes.
- LeetCode uses its website GraphQL endpoint. The public query may be restricted or change. Up to 20 recent records are requested. A 24-hour delay reduces exposure to ongoing rounds. Contest summaries appear separately because submissions lack a reliable contest clock. Problem metadata is best effort.
- Outcomes use the first observed acceptance per problem and scope. A retry is another observed submission in that group. An unresolved attempt may have been solved outside the window. Topic counts can overlap. Difficulty scales stay separate.
- In Submission History, add a judge diagnostic or a known cause. The report uses the confirmed label first, then diagnostic keywords, then broad verdict groups. Wrong answers alone cannot establish the bug. Corrections are practice suggestions. Session edits reset on reload or a new lookup. Print the improvement report to keep a PDF.
- Local JSON endpoints are GET /api/health, POST /api/analyze with codeforces and/or leetcode strings, and POST /api/review with the returned rows array and optional diagnostic or cause fields. The server binds to loopback by default. This is a local application without production authentication or abuse controls.

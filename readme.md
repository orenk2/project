These are the rules for the code: (you can add more later)

- Communicate clearly and early
- Complete tasks on time or inform the team
- Follow project and coding standards
- Use Git correctly (pull before push, clear commits)
- Discuss major changes before making them
- Be open to feedback and help the team

### Generate TLS certificates for development

Before running the server, generate a self-signed certificate:
for windows:
```bash
git switch main
git fetch
git pull
cd server
openssl req -x509 -newkey rsa:2048 -nodes `
	-keyout key.pem `
	-out cert.pem `
	-days 365
skip until common name and then write
quic-server
```
then write this:
```bash
	openssl x509 -in cert.pem -noout -subject
```
expected output should be:
```bash
	subject= /CN=quic-server
```

for mac:
```bash
git switch main
git fetch
git pull
cd server
openssl req -x509 -newkey rsa:2048 -nodes \        
  -keyout key.pem \
  -out cert.pem \
  -days 365
skip until common name and then write
quic-server
```
then write this:
```bash
	openssl x509 -in server/cert.pem -noout -subject
```
expected output should be:
```bash
	subject= /CN=quic-server
```
GitHub Team Workflow (Complete)
This guide explains how our team works together on GitHub efficiently. Follow all steps to avoid conflicts and keep main stable.
# GitHub Team Workflow (Complete)

This guide explains how our team works together on GitHub efficiently. Follow all steps to avoid conflicts and keep `main` stable.

---

## Step 1: Main Branch
- `main` is always the working, stable version.
- Never push code directly to `main`.
- All changes must go through Pull Requests to keep the branch safe.

---

## Step 2: Create a Branch for Your Task
- One branch per task.
- Branch naming format: `yourname-task`  
  Example: `oren-login`

**Create a new branch from main:**
```bash
git switch main        # Switch to main
git fetch
git pull                 # Update local main
git checkout -b yourname-task   # Create and switch to new branch

Step 3: Make Changes and Commit
	•	Work on your branch.
	•	Make small, focused commits.
	•	Use meaningful commit messages.
Example: Fix navbar layout

Commands to stage, commit, and push changes

git add .                      # Stage changes
git commit -m "Describe your change"  # Commit with message
git push origin yourname-task   # Push branch to GitHub
Step 4: Open a Pull Request
	1.	Push your branch to GitHub.
	2.	Go to the repository page.
	3.	Click Compare & pull request.
	4.	Add a description of your changes.
	5.	Select main as the target branch.
	6.	Request at least one teammate to review.
	7.	Merge after approval.

Merge the Pull Request on GitHub:
	•	Click Merge pull request.
	•	Optionally delete the branch after merging (see below).

Step 5: Delete Branch After Merge

Delete local branch:
    git branch -d yourname-task

Delete remote branch:
    git push origin --delete yourname-task

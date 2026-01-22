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
     localhost
```
then write this:
```bash
	openssl x509 -in cert.pem -noout -subject
```
expected output should be:
```bash
	subject= /CN=localhost
```

for mac:
```bash
    git switch main
    git pull
    cd server
    openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 365
    skip until common name and then write
    localhost    
```
then write this:
```bash
	openssl x509 -in server/cert.pem -noout -subject
```
expected output should be:
```bash
	subject= /CN=localhost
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

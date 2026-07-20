# Namecheap Quick Deployment

The routine deployment command updates the existing question-bank and student
practice Passenger applications. It preserves the working server-managed
`.htaccess`, `public/`, and `passenger_wsgi.py` files, along with student data,
uploads, feedback notes, and review logs.

## First-Time Setup

1. In Namecheap cPanel, enable **Manage Shell** if it is not already enabled.
2. Copy `.deploy.env.example` to `.deploy.env`.
3. Replace `NAMECHEAP_HOST` with the server hostname shown in cPanel or the
   Namecheap Hosting Welcome email.
4. Prefer an SSH key so deployment does not require repeated passwords. Create
   a dedicated key locally, then import and authorize its **public** key in
   cPanel under **SSH Access > Manage SSH Keys**:

   ```bash
   ssh-keygen -t rsa -b 4096 -f ~/.ssh/papercuts_namecheap
   cat ~/.ssh/papercuts_namecheap.pub
   ```

   Paste the output of the second command into cPanel's **Import Key** form,
   leave the private-key field empty, import it, then click **Manage >
   Authorize**. Set this in `.deploy.env`:

   ```text
   NAMECHEAP_SSH_KEY=~/.ssh/papercuts_namecheap
   ```

The local `.deploy.env` file is ignored by Git and by deployment.

## Preview

Always begin with:

```bash
./scripts/deploy_namecheap.sh --dry-run
```

This runs the unit and cross-app smoke tests and prints every file that rsync
would upload. It does not change the server.

## Deploy

After checking the preview:

```bash
./scripts/deploy_namecheap.sh --deploy
```

Type `DEPLOY` when prompted. The script then:

1. uploads changed files to `qbapp-live` and `reviewapp`;
2. saves overwritten server files under `/home/papesbdy/deploy-backups/`;
3. restarts both CloudLinux Passenger applications; and
4. checks one live route on each domain.

Use `--install-deps` only when `requirements.txt` has changed:

```bash
./scripts/deploy_namecheap.sh --deploy --install-deps
```

The deployment intentionally does not use rsync's `--delete` option.
It compares file contents rather than timestamps, so server-side timestamp
differences do not trigger unnecessary uploads.

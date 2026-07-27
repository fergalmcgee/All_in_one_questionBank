# Paper Cuts gateway homepage

This folder is a standalone static website for `https://papercuts.school`.
It does not need Python, Passenger, a database, or a build step.

## Preview locally

From the project root:

```bash
python3 -m http.server 4173 --directory gateway
```

Then open `http://localhost:4173`.

## Upload through cPanel

1. In **cPanel → Domains**, confirm the document root for `papercuts.school`.
   It is commonly `public_html`, but use the path shown in cPanel.
2. Open that directory in **File Manager**.
3. Back up any existing homepage files.
4. Upload the **contents** of this `gateway` folder, not the folder itself.
5. Confirm that `index.html` sits directly inside the document root.
6. Visit `https://papercuts.school` in a private browser window.

The homepage links to the existing Question Bank and Review subdomains.

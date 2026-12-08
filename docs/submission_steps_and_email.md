# GitHub, Deployment, and Submission Steps

## 1. Check the project on your computer

1. Extract the submission ZIP to a folder you can find, such as `Desktop/STAGE_X_MICROSOFT_INTELLIGENCE_HUB_SUBMISSION`.
2. Open PowerShell in that folder.
3. Run `python -m pip install -r requirements.txt`.
4. Run `python -m pytest -q`. The verified workspace run passed 14 tests.
5. Start the site with `python -m streamlit run app.py`. Open the local URL printed by Streamlit. This is local only; it is not a public deployment link.

## 2. Publish the source to GitHub

1. Sign in to GitHub and create a new repository named `microsoft-intelligence-hub`. Choose **Private** unless the assessment instructions require a public repository.
2. Do not upload a real `.env` file or API key. The project includes `.env.example`; the `.gitignore` excludes `.env` and local caches.
3. Recommended beginner flow: install GitHub Desktop, choose **File > Add Local Repository**, select the extracted submission folder, create a repository there if prompted, enter the commit message `Prepare Microsoft Intelligence Hub submission`, commit to `main`, then choose **Publish repository**.
4. If using Git in PowerShell instead, open the project folder and run:

   ```powershell
   git init
   git add .
   git status --short
   git commit -m "Prepare Microsoft Intelligence Hub submission"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/microsoft-intelligence-hub.git
   git push -u origin main
   ```

5. Before `git commit`, review `git status --short` and confirm there is no `.env`, password, API key, or unrelated personal file. Replace `YOUR-USERNAME` with your GitHub username. Copy the repository page URL after the push succeeds.

## 3. Deploy the website on Render

The project has a `Dockerfile`, `render.yaml`, and startup script. Deployment needs your own Render account and GitHub connection; it was not created from this workspace.

1. Sign in to Render and connect the GitHub account that holds the repository.
2. From the Render Dashboard choose **New > Blueprint**, select `microsoft-intelligence-hub`, and review the resources shown from `render.yaml`.
3. The included configuration uses a paid Starter web service and a 1 GB persistent disk for SQLite. Confirm the current charge shown in Render before you deploy. Render states persistent disks require paid services and lists disk storage separately from compute pricing. [Render disk documentation](https://render.com/docs/disks), [Render pricing](https://render.com/pricing).
4. Click **Deploy Blueprint** only after you have reviewed the resource and cost. No API key is required for the core dashboard; AI extraction is optional. If you choose to enable it, add `AI_PROVIDER=openai`, `OPENAI_API_KEY`, and optionally `OPENAI_MODEL` through Render's environment/secret settings, never in GitHub.
5. After Render reports the service live, open the assigned `onrender.com` URL. Check the home page, search, role and country filters, source links, charts, and downloads. Also open `<your-render-url>/_stcore/health`; it should return `ok`.
6. Restart or redeploy once and confirm saved data remains. The app's database is configured on the persistent disk. Record the public URL only after these checks pass.

This deployment approach has a single persistent disk and one service instance. It is appropriate for this assessment-scale app; for a larger multi-instance product, migrate SQLite to managed PostgreSQL.

## 4. What to upload to the assessment portal

Use the provided `STAGE_X_MICROSOFT_INTELLIGENCE_HUB_SUBMISSION.zip` if the portal accepts ZIP files. If the portal asks for individual deliverables, upload the editable Word report and PDF report, and provide the GitHub repository URL and tested public website URL in their separate fields. Include the dashboard screenshots only if the portal requests them; they are inside the submission folder. Do not enter a local URL such as `localhost:8501` as the live site.

The workspace currently has no GitHub remote and no deployed public URL. Fill those two items only after your own GitHub publish and Render verification.

## 5. Email text to your professor

Replace every bracketed item before sending. Use your professor's real name and email address from your course materials; neither is stored in this project.

**Subject:** Stage-X Space Data Analyst Assessment – Microsoft Intelligence Hub

**Email:**

Dear Professor [Last Name],

I am submitting my Stage-X Space Data Analyst assessment project, the Microsoft Intelligence Hub. The submission includes the source code, SQLite database, collected datasets and exports, project documentation, dashboard screenshots, and final report.

GitHub repository: [paste your GitHub repository URL]

Live dashboard: [paste your tested Render URL, or write “Not deployed” if you have not deployed it]

Attached: [submission ZIP / PDF report / any other files required by the portal]

The project uses public Microsoft sources. Product mentions are labeled as review-needed where appropriate, and AI extraction is optional; the dashboard and rule-based processing work without an AI key.

Kind regards,
[Your full name]
[Course, section, or student ID if required]

## Final checklist

- [ ] Project starts locally and the tests pass.
- [ ] GitHub repository is published and contains no secrets.
- [ ] Render resource plan and price are reviewed before deployment.
- [ ] Live URL and health endpoint were opened and checked.
- [ ] Report, ZIP, GitHub URL, and live URL meet the portal's required format.
- [ ] Email placeholders are replaced; professor's email comes from the official course source.

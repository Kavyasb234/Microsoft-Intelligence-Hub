# Deployment Guide

## Local run

Use Python 3.10 or newer. Install dependencies with `python -m pip install -r requirements.txt`, then start the combined Streamlit frontend and Python data layer with `python -m streamlit run app.py`. The application initializes SQLite at `data/database/intelligence_hub.db` by default. This project does not expose a separate REST API or require a Node frontend build.

## Render deployment

The repository includes `Dockerfile`, `docker-entrypoint.sh`, and `render.yaml`. Push the project to a GitHub repository, connect that repository in Render, and deploy its Blueprint. The configuration stores SQLite under a persistent disk mounted at `/var/data`; the entrypoint seeds that disk with the bundled database on first start. Set any optional AI key through Render's secret environment-variable settings. Do not commit `.env` or credentials.

The included Render Blueprint uses a paid Starter web service and a 1 GB persistent disk. Render's current pricing lists persistent disk storage separately at $0.25 per GB per month; compute is charged separately. Confirm the current plan and total price in Render before deploying. Render documents that disks require paid services and limit a service to one instance. [Render persistent disk docs](https://render.com/docs/disks), [Render pricing](https://render.com/pricing). Scraping requires outbound network access and still honors the registered hosts' `robots.txt` rules.

## Deployment status

Deployment files are prepared but no cloud account has been connected or live deployment created in this workspace. Therefore there is no tested public URL to report. After deployment, open the provider URL, verify `/_stcore/health`, navigate through the data pages, and confirm the persistent database survives a restart. Never describe a local run as a live deployment.

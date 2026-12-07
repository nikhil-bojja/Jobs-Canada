# Canada Career Radar
Toronto-first AI and data job dashboard. No paid API keys. Public ATS feeds only; third-party job portals are search links, not scraped sources. Configured sources are candidates and may fail. Source health is displayed. Trends count first discoveries, not all Canadian vacancies. The first scan is a baseline. Application tracking is local to each browser.

## Deploy
Settings > Pages > Build and deployment > Source > GitHub Actions. Run Collect and publish jobs from Actions if needed. Workflow runs every three hours (GitHub scheduling may be delayed). Test locally: python -m unittest discover -s tests -v. Run collector: python collector/collect.py. Serve docs: python -m http.server 8000 --directory docs.

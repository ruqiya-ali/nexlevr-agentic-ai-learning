# Daily Fitness Digest Assistant

NEXLEVR Agentic AI Developer Internship, Beginner Task 2

## What this project does

This is a Python notebook that reads five fitness RSS feeds, takes the latest articles, and asks a Gemini model to write a short digest. The digest has five bullet points, each with a link, plus three social post ideas for a fitness brand.

## Sources

1. Born Fitness: https://www.bornfitness.com/feed/
2. Blogilates: https://www.blogilates.com/feed/
3. The Fitnessista: https://fitnessista.com/feed/
4. Muscle & Fitness: https://www.muscleandfitness.com/feed/
5. MyFitnessPal Blog: https://blog.myfitnesspal.com/feed/

## How it works

1. The code downloads each feed with `requests` and reads it with `feedparser`.
2. It collects each article's title, date, link and a short summary.
3. It sends them to Gemini (`gemini-3.5-flash-lite`) with a prompt that says to use only the supplied articles and not to add facts.
4. It prints the digest and saves it as `sample_digest.md`.

I tested each feed on its own first, then ran all five together. All five feeds returned HTTP status 200.

## How to run it

1. Open `task02_daily_digest.ipynb` in Google Colab.
2. Add your Gemini API key to Colab Secrets as `GEMINI_API_KEY`.
3. Run the cells in order. The digest runs on demand when you press Run; nothing is scheduled.

## Files

## Files
- `task02_daily_digest.ipynb` : the notebook
- `sample_digest.md` : output from one run
- `colab-secrets-setup.png` : screenshot showing `GEMINI_API_KEY` configured in Google Colab Secrets
- `daily-fitness-digest-output.png` : screenshot of the combined digest output
- `single-feed-digest-output.png` : screenshot from testing a single RSS feed

## Limitations

- The model sees only each article's title, date, link and a short summary, not the full article. Some bullets are therefore general, such as one that only announces a workout calendar.
- The digest is only as fresh as the feeds. Some feeds update rarely.
- Some sites block automated requests, so a feed could stop working.
- I checked the output by comparing it with the article links. It can still contain mistakes, so a person should review it before posting.

## Notes

The data comes from public RSS feeds. I wrote and tested this code myself in Google Colab, using Perplexity as an AI assistant to help me learn.

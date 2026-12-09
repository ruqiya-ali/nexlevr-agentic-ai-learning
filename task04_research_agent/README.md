# Task 04: Research Agent (Emaar Properties)

A research agent that uses public information about one company, Emaar Properties, to write a cited brief.

## How it works
1. Searches the web and fetches Emaar's official pages.
2. Gives each source a number and asks the model (gemini-3.5-flash-lite) to write a brief with citations.
3. Checks that every cited source number exists.
4. Marks facts without support as "Unverified".
5. Asks a human to approve the brief before saving it as `brief.md`.

## Files
- `task04_research_agent.ipynb`: the notebook with all the code
- `brief.md`: the approved brief
- `evaluation.xlsx`: 12 test questions with my grading
- Screenshots of the outputs

## Screenshots
![Search results](01_search_results.png)
![Page text lengths](02_page_text_lengths.png)
![Brief output and approval](04_brief_output.png)
![Evaluation part 1](06_evaluation_output_part1.png)
![Evaluation part 2](07_evaluation_output_part2.png)

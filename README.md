# Tool-Using AI: Fitness Class Timetable Lookup

NEXLEVR Agentic AI Developer Internship, Beginner Task 1

## What this project does
This is a small Python script in which an AI model (Gemini) can ask my code to run one function. The function looks up the day, time and trainer of a fitness class in a local file. The AI uses the result to answer the user's question.

## About the data
The classes in classes.json (Yoga Flow, Strength Basics, Morning Cardio) are fictional demo data that I created for this task. They do not belong to a real studio.

## How the tool-use loop works
1. The user asks a question, for example "When is the Yoga Flow class?"
2. My script sends the question to Gemini, along with a description of the function get_class_time.
3. Gemini decides it needs the timetable and replies with a request to run get_class_time with the class name. Gemini does not run the function itself.
4. My Python code runs the function, which reads classes.json, and gets the result.
5. My code sends the result back to Gemini, and Gemini writes the final answer.

If the question does not need the timetable (for example "Hello"), Gemini answers directly and the function is not used.

## Files
- task01_tool_using_ai.ipynb: the full code, run in Google Colab
- classes.json: the fictional timetable data
- sample_log.txt: the printed output from my test run

## How to run it
1. Open the notebook in Google Colab.
2. Create a free Gemini API key in Google AI Studio.
3. Save it in Colab Secrets with the name GEMINI_API_KEY and switch notebook access on. The key is not stored in the code or in this repository.
4. Put a free model that supports function calling in the MODEL line.
5. Run the cells in order.

Tested with: gemini-3.5-flash-lite, in Google Colab.

## What I tested
- "When is the Yoga Flow class?" -> the AI asked for the tool and answered Monday, 6:00 PM with Sara.
- "Who teaches strength basics?" -> the AI asked for the tool and answered Ali.
- "What time is the Pilates class?" -> the function returned found: False, and the AI said it could not find that class instead of making up a time.
- "Hello, how are you?" -> the AI replied normally without using the tool.

## Sample output
~~~
1. USER QUESTION: When is the Yoga Flow class?
2. AI ASKED FOR TOOL: get_class_time with input {'class_name': 'Yoga Flow'}
3. MY PYTHON CODE RAN THE FUNCTION. RESULT: {'found': True, 'class_name': 'yoga flow', 'day': 'Monday', 'time': '6:00 PM', 'trainer': 'Sara'}
4. RESULT SENT BACK TO THE AI
5. FINAL ANSWER: The Yoga Flow class is on Monday at 6:00 PM with Sara.
~~~

## Limitations
- It only knows three fictional classes.
- It handles one tool request per question, which is enough for this task.
- The model sometimes returns a temporary "server busy" error, so the script retries up to five times.

## Notes
Built as part of my learning in AI agents. I used Perplexity as an AI learning assistant to help me understand the code, and I ran and tested it myself.

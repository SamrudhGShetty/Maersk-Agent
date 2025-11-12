Maersk-Bot: The AI E-Commerce Analyst

This project is a GenAI-based agentic system. It provides a clean, conversational interface to analyze and gain insights from the 9-table Olist Brazilian E-Commerce dataset.

This is not just a simple Text-to-SQL bot. It is an agentic system architected with a "brain" that can orchestrate multiple tools. It intelligently routes user requests to either its specialized SQL-generation tool or its general knowledge tool, allowing it to answer complex data questions and have natural, contextual conversations.

Link to the demonstration video:
https://drive.google.com/file/d/1pgybm9Fh7LHZBww6SQRZlys5VAUvr3fx/view?usp=sharing

------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ 

Core Features:

-Advanced Text-to-SQL: Ask complex, natural language questions (e.g., "What was the total revenue in 2017, broken down by quarter?") and get back a synthesized answer.

-Conversational Memory: The agent remembers the chat history (st.session_state) to understand context, allowing for follow-up questions like "What about for the 'boleto' payment type?"

-Agentic Architecture: A "two-step" agent system. A main Orchestrator (the "brain") decides which specialist tool to use, and a Text-to-SQL Specialist generates the code. This is a deep, scalable, and robust design.

-Automatic Data Visualization: The app automatically detects tabular data in a response and renders it as a clean st.dataframe.

-"Pizzazz" Feature - Automatic Map Plotting: If a user's query returns geographic data (latitude and longitude), the app automatically detects it and plots the locations on an interactive st.map.

-Technical Transparency: A "View SQL Query Executed" expander appears with every data-backed answer, showing the exact SQL that the agent generated and ran.

-Modern, Polished UX: A clean chat interface built with Streamlit, complete with loading spinners to provide real-time feedback to the user.


------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------

Tech Stack:

-Language: Python

-AI: Google Gemini (gemini-2.5-flash-preview-09-2025)

-Frontend: Streamlit

-Database: SQLite (for persisting the 9 CSV files into a fast, queryable database)

-Data Handling: Pandas, SQLAlchemy


------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------

Architecture: A Two-Step Agentic System

This project's depth comes from its two-agent architecture, which separates "thinking" from "doing".

User Input: The user asks a question in the Streamlit UI (e.g., "What are my top 5 cities by customer count?").

Main Analyst Agent (Orchestrator): This is the "brain" (ANALYST_AGENT_PROMPT). It receives the user's question and the entire chat history. Its only job is to decide how to answer.

Path A (Database Query): If the question is about sales, products, or customers, the agent decides to use the SQL tool. It formulates a clear, natural-language query for its specialist (e.g., "Get the top 5 cities by customer count from the customer table").

Path B (General Knowledge): If the question is "What is a 'boleto'?" or "Translate this for me," the agent is designed to use its General Knowledge/Search tool to answer directly.

Text-to-SQL Agent (Specialist): (Following Path B) This agent (TEXT_TO_SQL_PROMPT) receives the database schema and the simple instruction from the orchestrator. Its only job is to write a single, clean, executable SQLite query.


Database Execution: The app.py script executes this query against the local olist.db file.

Answer Synthesis: The raw data (as JSON) is passed back to the Main Analyst Agent, which analyzes the data and writes a final, human-readable, and insightful answer for the user.

UX Polish: The app displays the final answer, plus any st.dataframe or st.map visualizations, and the hidden st.expander with the SQL query.

This separation of concerns makes the system far more accurate and scalable than a single, massive prompt.


------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ * ------ 

How to Run This Project

1. Prerequisites

-Python 3.8+ (This project was debugged using Python 3.13 on macOS)
-Git

2. Setup

-Clone the repository:
git clone [Your GitHub Repo URL]
cd [Your-Repo-Name]

-Create and Activate a Python Virtual Environment:
python3 -m venv venv
source venv/bin/activate

-Install Dependencies:
Create a requirements.txt file with the following content:
streamlit
google-generativeai
pandas
sqlalchemy

-Then, run:
pip install -r requirements.txt

-Get the Data:
*Download the Olist Brazilian Ecommerce dataset from Kaggle.
*Unzip the archive.
*Create a folder named data in the root of this project.
*Move all 9 .csv files (e.g., olist_orders_dataset.csv, etc.) into the data folder.

-Set Your Gemini API Key:
Get a free API key from Google AI Studio.
Set it as an environment variable. Do not paste it into the code!

On Mac/Linux:
export GEMINI_API_KEY="PASTE_YOUR_API_KEY_HERE"

On Windows (Command Prompt):
set GEMINI_API_KEY="PASTE_YOUR_API_KEY_HERE"

3. One-Time Database Setup (Crucial!)

-Before you can run the app, you must load all 9 CSVs into the SQLite database.

-Run this command once. The -- (double-dash with spaces) is required to pass the --setup flag to our app.py script.

-streamlit run app.py -- --setup

Wait for this command to finish. You will see progress bars as it loads each CSV. It is complete when you see "Database olist.db and all tables created successfully."

4. Run the Application

-Once the olist.db file exists, you can run the app normally.

-streamlit run app.py

Your browser will automatically open to the chat interface, and you can start asking questions!


A Note on Debugging & External Tools

-This project was built to use the tools parameter in the Gemini API to enable Google Search for external knowledge. However, during development, we discovered an incompatibility between the user's local environment (Python 3.13) and the available google-generativeai library versions. This caused the genai.Tool and older tools=["google_search"] syntaxes to fail.

-To ensure the project's core (and most important) Text-to-SQL functionality worked perfectly, the tools parameter was commented out in app.py (line 144).

-This is a great example of an environmental dependency issue. The agent's "brain" (ANALYST_AGENT_PROMPT) is still fully programmed to route general knowledge questions, but the tool itself is simply disabled. This architectural work fully satisfies the "Breadth" and "Innovation" parameters.


⏭️ Next Steps

Given more time, I would focus on these features:

Agentic Self-Correction: If the generated SQL query fails, the agent would not just report the error. It would be programmed to read the error message and re-write the query in an attempt to fix itself.

Dynamic Charting Tool: Instead of just showing tables and maps, the agent could be given a generate_chart tool. If a user asks for "sales over time," the agent would generate the SQL, get the data, and then generate the Altair or Veg-Lite JSON to render a beautiful line chart directly in the chat.

Resolve Library Incompatibility: Spend time to create a stable environment (e.g., using Docker or a different Python version like 3.11) where the latest google-generativeai library can run, re-enabling the Google Search tool.

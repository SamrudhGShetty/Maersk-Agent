import streamlit as st
import google.generativeai as genai
import pandas as pd
import sqlalchemy as db
import os
import sys
import json
import time

# --- Configuration & Setup ---

# Database file name
DB_FILE = "olist.db"
DB_URI = f"sqlite:///{DB_FILE}"

# Set up Streamlit page
st.set_page_config(
    page_title="Maersk E-Commerce Analyst",
    page_icon="🤖",
    layout="wide"
)

# Title
st.title("🤖 Maersk E-Commerce Analyst Agent")
st.caption("I can answer questions about the Olist e-commerce dataset, provide external knowledge, and more.")

# --- Gemini API Configuration ---

try:
    # Get API key from environment variable
    GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
    genai.configure(api_key=GEMINI_API_KEY)
except KeyError:
    st.error("Please set the GEMINI_API_KEY environment variable. You can get a key from Google AI Studio.")
    st.info("On macOS, run this in your terminal: export GEMINI_API_KEY=\"YOUR_API_KEY_HERE\"")
    st.stop()
except Exception as e:
    st.error(f"Error configuring Gemini API: {e}")
    st.stop()

# --- Database Setup (One-Time) ---

# Function to load CSVs into SQLite
def setup_database():
    """
    Loads all Olist CSVs from the './data' directory into a single SQLite
    database file (olist.db). This is a one-time setup.
    """
    st.info("Starting one-time database setup...")
    data_dir = './data'
    try:
        csv_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
        if not csv_files:
            st.error(f"No CSV files found in '{data_dir}'. Please download the Olist dataset and place the CSVs there.")
            return

        engine = db.create_engine(DB_URI)
        
        with st.spinner("Loading CSVs into database... this may take a moment."):
            total_files = len(csv_files)
            for i, csv_file in enumerate(csv_files):
                st.progress((i + 1) / total_files, text=f"Loading: {csv_file}")
                file_path = os.path.join(data_dir, csv_file)
                # Clean table name (remove .csv, replace hyphens)
                table_name = os.path.splitext(csv_file)[0].replace('-', '_')
                
                # Use pandas to read CSV and infer types
                df = pd.read_csv(file_path)
                
                # Write to SQLite
                df.to_sql(table_name, engine, if_exists='replace', index=False)
                
            st.success(f"Database `{DB_FILE}` and all tables created successfully.")
            st.info("You can now run the app normally: `streamlit run app.py`")
        
    except FileNotFoundError:
        st.error(f"Error: The directory '{data_dir}' was not found.")
        st.info("Please create a 'data' directory and place the Olist CSVs inside it.")
    except Exception as e:
        st.error(f"An error occurred during database setup: {e}")

# --- Database Helper Functions ---

@st.cache_resource
def get_db_engine():
    """Returns a cached SQLAlchemy engine instance."""
    try:
        engine = db.create_engine(DB_URI)
        return engine
    except Exception as e:
        st.error(f"Error creating database engine: {e}")
        st.stop()

@st.cache_data
def get_db_schema(_engine):
    """
    Returns a string representation of the database schema (tables and columns).
    This is cached to avoid repeated introspection.
    """
    try:
        inspector = db.inspect(_engine)
        schema_info = {}
        tables = inspector.get_table_names()
        
        for table in tables:
            columns = inspector.get_columns(table)
            schema_info[table] = [col['name'] for col in columns]
            
        return json.dumps(schema_info, indent=2)
    except Exception as e:
        st.error(f"Error retrieving database schema: {e}")
        return None

def run_sql_query(engine, query):
    """
    Executes a SQL query against the database.
    Returns:
        (pd.DataFrame, None) on success, with an optional truncation note.
        (None, str) on failure, with an error message.
    """
    try:
        with engine.connect() as connection:
            result = pd.read_sql_query(query, connection)
            
        # Truncate result if too large to display cleanly
        truncation_note = None
        if len(result) > 50:
            truncation_note = f"(Result truncated to first 50 rows)"
            return result.head(50), truncation_note
        
        return result, None # (Data, No Note)
        
    except Exception as e:
        return None, f"Error executing SQL query: {e}. Please check the query syntax and table/column names."


# --- Generative AI (Gemini) Core Functions ---

# Initialize the generative model
model = genai.GenerativeModel(
    model_name="gemini-2.5-flash-preview-09-2025",
    generation_config={"temperature": 0.2},
    # Enable Google Search grounding
    #tools=["google_search"]
)

# System prompt for the Text-to-SQL agent
TEXT_TO_SQL_PROMPT = """
You are an expert Text-to-SQL agent for a Brazilian E-Commerce dataset (Olist).
Your task is to generate a *single, executable SQLite query* based on the user's question and the database schema.
You must not answer the question directly. You must only output the SQL query.

DATABASE SCHEMA:
{schema}

USER QUESTION:
"{question}"

RULES:
1.  **Only output a single SQLite query.** Do not include any other text, explanation, or markdown formatting (like ```sql).
2.  The schema is provided above. **Only use table and column names from the schema.**
3.  Pay close attention to column names and data types.
4.  If a question is complex, break it down using subqueries or Common Table Expressions (CTEs).
5.  All tables are in the schema. Do not invent tables.
6.  The `olist_order_payments_dataset` `payment_type` column includes values like 'credit_card', 'boleto', 'voucher'.
7.  Timestamps like `order_purchase_timestamp` are in string format (e.g., '2017-10-02 10:56:33'). You can use `STRFTIME` or standard string comparisons. For example, to get data from 2017, use `WHERE order_purchase_timestamp LIKE '2017%'`.

SQL QUERY:
"""

# System prompt for the main orchestrator/analyst
ANALYST_AGENT_PROMPT = """
You are 'Maersk-Bot', a conversational AI analyst for an e-commerce company.
You are helpful, insightful, and clear in your explanations.
You have access to two tools:
1.  `run_sql_query(query)`: Use this to answer questions about sales, products, customers, orders, etc., by running a SQL query.
2.  `Google Search(query)`: Use this for general knowledge, definitions (e.g., "What is a 'boleto'?"), or info *outside* the database (e.g., "Tell me more about 'cama_mesa_banho' products"). This tool is part of your core capabilities.

Here is the conversation history (for context):
{history}

Here is the user's new request:
"{question}"

**Your Task:**
Based on the user's request and the history, decide what to do.

1.  **If the question is about sales, products, customers, orders, or other data in the e-commerce database:**
    * Formulate a natural language question *for the Text-to-SQL agent*.
    * Respond *only* with a JSON object with the key "database_query":
        {{"database_query": "Your natural language query for the SQL agent"}}
    * Example: {{"database_query": "What are the top 5 product categories by number of orders?"}}

2.  **If the question is a general knowledge question, a definition, a translation, or a follow-up that *doesn't* require new data:**
    * You can use your built-in Google Search tool if needed.
    * Answer the question directly and conversationally.
    * Respond *only* with a JSON object with the key "chat_response":
        {{"chat_response": "Your full, conversational answer."}}
    * Example: {{"chat_response": "A 'boleto' is a popular Brazilian payment method..."}}

3.  **If the question is ambiguous:**
    * Ask a clarifying question.
    * Respond with: {{"chat_response": "I'm not sure I understand. Could you please clarify...?"}}

Think step-by-step about the user's intent.
"""

def get_gemini_response(prompt, retries=3, delay=5):
    """
    Helper function to call the Gemini API with retry logic for rate limiting.
    """
    for attempt in range(retries):
        try:
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            if "RESOURCE_EXHAUSTED" in str(e) or "429" in str(e):
                st.warning(f"Rate limit hit. Retrying in {delay}s... (Attempt {attempt + 1}/{retries})")
                time.sleep(delay)
                delay *= 2  # Exponential backoff
            else:
                st.error(f"Gemini API Error: {e}")
                return None
    st.error("Failed to get response from Gemini after several retries.")
    return None

def get_agent_decision(history, question):
    """
    Calls the main Analyst Agent to decide which tool to use.
    """
    history_str = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history])
    prompt = ANALYST_AGENT_PROMPT.format(history=history_str, question=question)
    
    response_text = get_gemini_response(prompt)
    if not response_text:
        return {"chat_response": "Sorry, I encountered an error trying to understand your request."}

    try:
        # Clean the response to get valid JSON
        if response_text.startswith("```json"):
            response_text = response_text[7:-3].strip()
        
        decision = json.loads(response_text)
        return decision
    except json.JSONDecodeError:
        st.warning(f"Failed to decode agent decision: {response_text}")
        # Fallback: assume it's a chat response
        return {"chat_response": response_text}

def get_sql_query(schema, question_for_sql):
    """
    Calls the Text-to-SQL agent to generate a SQL query.
    """
    prompt = TEXT_TO_SQL_PROMPT.format(schema=schema, question=question_for_sql)
    
    query = get_gemini_response(prompt)
    if query:
        # Clean up potential markdown
        query = query.replace("```sql", "").replace("```", "").strip()
    return query

def synthesize_sql_answer(history, question, sql_query, sql_result_df, sql_error):
    """
    Takes the SQL query and its result, and generates a final,
    human-readable answer for the user.
    """
    history_str = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history])
    
    if sql_error:
        # If the SQL query failed, ask the model to interpret the error
        prompt = f"""
        You are Maersk-Bot.
        The user asked: "{question}"
        I tried to run the SQL query:
        `{sql_query}`
        But it failed with this error:
        "{sql_error}"
        
        Please apologize and explain this technical error to the user in a simple, non-technical way.
        Do not suggest a new query. Just explain the error clearly.
        """
    else:
        # If the query succeeded, ask the model to analyze the results
        result_str = sql_result_df.to_json(orient='records')
        prompt = f"""
        You are Maersk-Bot.
        The user asked: "{question}"
        I successfully ran this SQL query:
        `{sql_query}`
        And got this result as a JSON string:
        {result_str}

        Please analyze this result and provide a clear, insightful, and conversational answer to the user's original question.
        * Do not just list the data or say "Here is the data". *Explain* what it means.
        * If the result is a table, summarize the key findings.
        * If the user asked for a "what" or "which", provide the answer directly.
        * Be friendly and helpful.
        """
        
    response = get_gemini_response(prompt)
    return response if response else "I found the data, but had trouble interpreting it."

# --- Main Application Logic ---

def main():
    """The main Streamlit application loop."""
    
    # Get DB engine and schema
    engine = get_db_engine()
    schema = get_db_schema(engine)
    
    if not schema:
        st.error("Could not load database schema. Stopping.")
        st.stop()
    
    # Sidebar with schema info
    with st.sidebar:
        st.header("Data Context")
        st.caption("The agent has access to these tables:")
        with st.expander("Show Database Schema", expanded=False):
            st.json(schema)
        
        st.info("This is a demo for the Maersk AI/ML Hiring Assignment.")
        st.markdown("Built by SHETTY 😎") # TODO: Add your name!
        
    # Initialize chat history in session state
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": "Hi! How can I help you analyze the e-commerce data today?"}]

    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            # Display dataframes or maps if they exist in the message
            if "data" in message:
                st.dataframe(message["data"])
            if "map_data" in message:
                st.map(message["map_data"])
            if "sql_query" in message:
                with st.expander("View SQL Query Executed"):
                    st.code(message["sql_query"], language="sql")
            if "truncation_note" in message:
                st.caption(message["truncation_note"])

    # Chat input
    if prompt := st.chat_input("What is the average order value?"):
        
        # Add user message to history
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Main agent processing
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                
                # 1. Get agent's decision
                history_for_prompt = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
                decision = get_agent_decision(history_for_prompt, prompt)
                
                final_response = ""
                sql_query_for_display = None
                df_for_display = None
                map_data_for_display = None
                truncation_note_for_display = None
                
                if "database_query" in decision:
                    # 2. It's a DB query. Get the SQL.
                    question_for_sql = decision["database_query"]
                    with st.spinner("Formulating SQL query..."):
                        sql_query = get_sql_query(schema, question_for_sql)
                        sql_query_for_display = sql_query
                    
                    if not sql_query:
                        final_response = "I had trouble formulating a SQL query for that request. Could you try rephrasing?"
                    else:
                        # 3. Run the SQL query
                        with st.spinner("Querying the database..."):
                            # This is the corrected logic:
                            # `run_sql_query` returns (df, note) on success or (None, error_msg) on failure
                            df_result, note_or_error = run_sql_query(engine, sql_query)
                            
                            if df_result is None:
                                # This means an error occurred
                                df_for_synthesis = None
                                error_for_synthesis = note_or_error
                                truncation_note_for_display = None
                            else:
                                # This means success
                                df_for_synthesis = df_result
                                error_for_synthesis = None
                                truncation_note_for_display = note_or_error # This is the truncation note
                                
                        # 4. Synthesize the final answer
                        with st.spinner("Analyzing results..."):
                            # This is the corrected call:
                            final_response = synthesize_sql_answer(
                                history_for_prompt, 
                                prompt,                 # <-- This was the bug, it said Read_Me_File
                                sql_query,
                                df_for_synthesis,
                                error_for_synthesis
                            )
                            
                            if error_for_synthesis is None and df_for_synthesis is not None:
                                df_for_display = df_for_synthesis
                                
                                # --- "Pizzazz" Feature: Check for map data ---
                                cols = df_for_synthesis.columns.str.lower()
                                if 'customer_lat' in cols and 'customer_lng' in cols:
                                    st.write("Found location data, preparing map...")
                                    map_df = df_for_synthesis.copy()
                                    map_df.rename(columns={'customer_lat': 'lat', 'customer_lng': 'lon'}, inplace=True)
                                    map_data_for_display = map_df
                                elif 'geolocation_lat' in cols and 'geolocation_lng' in cols:
                                    st.write("Found location data, preparing map...")
                                    map_df = df_for_synthesis.copy()
                                    map_df.rename(columns={'geolocation_lat': 'lat', 'geolocation_lng': 'lon'}, inplace=True)
                                    map_data_for_display = map_df


                elif "chat_response" in decision:
                    # 2. It's a chat response.
                    final_response = decision["chat_response"]
                
                else:
                    final_response = "I'm sorry, I'm not sure how to handle that request."

            # Display the final response
            st.markdown(final_response)
            
            # Create the final message object for history
            assistant_message = {"role": "assistant", "content": final_response}
            
            if df_for_display is not None:
                st.dataframe(df_for_display)
                assistant_message["data"] = df_for_display
                
            if map_data_for_display is not None:
                st.map(map_data_for_display)
                assistant_message["map_data"] = map_data_for_display
            
            if sql_query_for_display:
                with st.expander("View SQL Query Executed"):
                    st.code(sql_query_for_display, language="sql")
                assistant_message["sql_query"] = sql_query_for_display
            
            if truncation_note_for_display:
                st.caption(truncation_note_for_display)
                assistant_message["truncation_note"] = truncation_note_for_display
                
            st.session_state.messages.append(assistant_message)


# --- Main execution ---
if __name__ == "__main__":
    # Check for special setup flag
    if "--setup" in sys.argv:
        setup_database()
    else:
        # Check if DB exists
        if not os.path.exists(DB_FILE):
            st.error(f"Database file `{DB_FILE}` not found.")
            st.info("Please run the one-time setup first:\n`streamlit run app.py --setup`")
            st.stop()
        
        main()
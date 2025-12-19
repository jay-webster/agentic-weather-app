import streamlit as st
import asyncio
import os
from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.sse import sse_client

# --- CONFIGURATION ---
# 🔴 TODO: Paste your Cloud Run URL here (must end in /sse)
MCP_SERVER_URL = "https://weather-mcp-4v4sc3n5qq-uc.a.run.app/sse"

PROJECT_ID = os.popen("gcloud config get-value project").read().strip()
LOCATION = "us-central1"

# Page Config
st.set_page_config(page_title="Weather Agent", page_icon="🌤️")
st.title("🌤️ Agentic Weather App")
st.markdown("Ask about weather, alerts, or forecasts. I'll figure out the location automatically.")

# Initialize Chat History
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display Chat History
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- THE AGENT LOGIC ---
async def run_agent_turn(user_prompt):
    """
    Connects to the backend, initializes Gemini, and runs a single turn of conversation.
    """
    # 1. Connect to the MCP Server
    async with sse_client(MCP_SERVER_URL) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            await session.initialize()
            
            # 2. Get Tools
            tools_list = await session.list_tools()
            gemini_tools = []
            for tool in tools_list.tools:
                gemini_tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })

            # 3. Setup Gemini
            client = genai.Client(vertexai=True, project=PROJECT_ID, location=LOCATION)
            chat = client.chats.create(
                model="gemini-2.0-flash",
                config=types.GenerateContentConfig(
                    system_instruction="""
                    You are a helpful weather assistant. 
                    RULES:
                    1. ALWAYS use the provided tools.
                    2. DO NOT write Python code.
                    3. 'get_forecast' ONLY accepts latitude/longitude.
                    """,
                    tools=[types.Tool(function_declarations=gemini_tools)]
                )
            )

            # Replay history so Gemini knows context
            # (In a real app, we would persist the chat object, but this is stateless for simplicity)
            for msg in st.session_state.messages[:-1]:
                # We skip re-sending tools for history to save tokens, just sending text context
                pass 

            # 4. Send User Message
            response = chat.send_message(user_prompt)

            # 5. Handle Tool Loops
            while response.candidates[0].content.parts[0].function_call:
                part = response.candidates[0].content.parts[0]
                fn = part.function_call
                
                # Show the user what's happening
                with st.status(f"🤖 Agent calling tool: `{fn.name}`...", expanded=True) as status:
                    st.write(f"Arguments: {fn.args}")
                    
                    # Execute Tool
                    result = await session.call_tool(fn.name, arguments=fn.args)
                    tool_output = result.content[0].text
                    
                    st.write(f"Result: {tool_output[:200]}...")
                    status.update(label="✅ Tool Executed", state="complete", expanded=False)

                # Send Result back to Gemini
                response = chat.send_message(
                    types.Part.from_function_response(
                        name=fn.name,
                        response={"result": tool_output}
                    )
                )

            return response.text

# --- CHAT INPUT ---
if prompt := st.chat_input("How's the weather in Miami?"):
    # 1. Show User Message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. Generate Response
    with st.chat_message("assistant"):
        if "REPLACE_ME" in MCP_SERVER_URL:
            st.error("❌ You forgot to update the MCP_SERVER_URL in app.py!")
        else:
            # Run the async agent loop
            response_text = asyncio.run(run_agent_turn(prompt))
            st.markdown(response_text)
            st.session_state.messages.append({"role": "assistant", "content": response_text})
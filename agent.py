import asyncio
import os
from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.types import CallToolResult

# --- CONFIGURATION ---
PROJECT_ID = os.popen("gcloud config get-value project").read().strip()
LOCATION = "us-central1"

# 🔴 TODO: ENSURE THIS IS YOUR CURRENT CLOUD RUN URL
# Example: "https://weather-mcp-fw235.us-central1.run.app/sse"
MCP_SERVER_URL = "https://weather-mcp-4v4sc3n5qq-uc.a.run.app/sse"

async def main():
    # Verify URL before starting
    if "REPLACE_THIS" in MCP_SERVER_URL:
        print("❌ Error: You forgot to update the MCP_SERVER_URL in agent.py!")
        return

    print(f"🔌 Connecting to MCP Server at: {MCP_SERVER_URL}...")
    
    async with sse_client(MCP_SERVER_URL) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            
            await session.initialize()
            tools_list = await session.list_tools()
            print(f"🛠️  Found {len(tools_list.tools)} tools: {[t.name for t in tools_list.tools]}")

            gemini_tools = []
            for tool in tools_list.tools:
                gemini_tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })

            client = genai.Client(vertexai=True, project=PROJECT_ID, location=LOCATION)
            
            print("\n🤖 Agent Ready! (Type 'quit' to exit)")
            
            # --- 🆕 UPDATED CHAT CONFIGURATION ---
            # We add 'system_instruction' to force tool usage and prevent code hallucination.
            chat = client.chats.create(
                model="gemini-2.0-flash",
                config=types.GenerateContentConfig(
                    system_instruction="""
                    You are a helpful weather assistant. You have access to real-time weather tools.
                    
                    RULES:
                    1. ALWAYS use the provided tools (get_coordinates, get_forecast) to answer questions.
                    2. DO NOT write Python code, pseudo-code, or generate 'tool_code' blocks.
                    3. The 'get_forecast' tool ONLY accepts 'latitude' and 'longitude'. DO NOT pass dates or city names to it.
                    4. If you need a forecast for a specific date (like 'this weekend'), get the full forecast first, then summarize the relevant part for the user.
                    """,
                    tools=[types.Tool(function_declarations=gemini_tools)]
                )
            )

            while True:
                user_input = input("\nYou: ")
                if user_input.lower() in ["quit", "exit"]:
                    break

                # Send User Input
                response = chat.send_message(user_input)

                # Loop to handle multiple tool calls (e.g. coordinates -> then forecast)
                # We keep checking if the agent wants to call ANOTHER tool until it's done.
                while response.candidates[0].content.parts[0].function_call:
                    part = response.candidates[0].content.parts[0]
                    fn = part.function_call
                    print(f"⚡ Agent is calling tool: {fn.name}({fn.args})")

                    # Execute Tool
                    result: CallToolResult = await session.call_tool(fn.name, arguments=fn.args)
                    tool_output = result.content[0].text
                    print(f"📥 Tool Output: {tool_output[:100]}...")

                    # Send Result back to Gemini
                    response = chat.send_message(
                        types.Part.from_function_response(
                            name=fn.name,
                            response={"result": tool_output}
                        )
                    )

                # Final Natural Language Answer
                print(f"🤖 Agent: {response.text}")

if __name__ == "__main__":
    import traceback
    try:
        asyncio.run(main())
    except Exception:
        print("\n🔍 DIAGNOSTIC REPORT:")
        traceback.print_exc()
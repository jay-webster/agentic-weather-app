import httpx
import asyncio
import sys

# 🔴 PASTE YOUR BASE CLOUD RUN URL HERE (No /sse at the end!)
# Example: "https://weather-mcp-fw235.us-central1.run.app"
BASE_URL = "https://weather-mcp-4v4sc3n5qq-uc.a.run.app"

async def test_endpoint(suffix):
    url = f"{BASE_URL}{suffix}"
    print(f"\n🔎 Testing: {url}")
    try:
        async with httpx.AsyncClient() as client:
            # We use a short timeout because SSE endpoints usually hang open
            response = await client.get(url, timeout=5)
            
            print(f"   Status Code: {response.status_code}")
            
            if response.status_code == 200:
                print("   ✅ SUCCESS! This is the correct URL.")
                return True
            elif response.status_code == 403:
                print("   ⛔ PERMISSION DENIED. Cloud Run is blocking public access.")
            elif response.status_code == 404:
                print("   ❌ NOT FOUND. Incorrect path.")
            else:
                print(f"   ⚠️ Unexpected response: {response.text[:100]}")
                
    except httpx.ReadTimeout:
        # A timeout is actually GOOD for SSE! It means the connection stayed open.
        print("   ✅ SUCCESS! (Connection held open, which means it's an SSE stream)")
        return True
    except Exception as e:
        print(f"   💥 Connection Failed: {e}")
    return False

async def main():
    if "REPLACE-ME" in BASE_URL:
        print("❌ Error: You forgot to update the BASE_URL in the script!")
        return

    print("🕵️  Scanning for correct MCP endpoint...")
    
    # Test the common paths
    paths = ["/sse", "/mcp/sse", "/messages", "/"]
    
    found = False
    for path in paths:
        if await test_endpoint(path):
            print(f"\n🎉 FOUND IT! Update your agent.py to use: {BASE_URL}{path}")
            found = True
            break
            
    if not found:
        print("\n😓 Could not find a working endpoint. Check your Cloud Run logs.")

if __name__ == "__main__":
    asyncio.run(main())
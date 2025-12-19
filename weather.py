from fastmcp import FastMCP
import httpx
import os

# Initialize
mcp = FastMCP("weather")

# Constants
NWS_API_BASE = "https://api.weather.gov"
GEO_API_BASE = "https://geocoding-api.open-meteo.com/v1/search"

# NWS requires an email in the User-Agent
USER_AGENT = "weather-app-jay/1.0 (myemail@example.com)"

async def make_request(url: str, params=None):
    """Helper to make safe API requests with correct headers"""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json" # CRITICAL: NWS fails without this!
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, params=params, timeout=20.0)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            # Print error to logs for debugging
            print(f"⚠️ API Error fetching {url}: {e}")
            return None

@mcp.tool()
async def get_alerts(state: str) -> str:
    """Get active weather alerts for a US state. Args: state (e.g. 'OH')"""
    url = f"{NWS_API_BASE}/alerts/active/area/{state}"
    data = await make_request(url)
    if not data or "features" not in data:
        return "Unable to fetch alerts."
    if not data["features"]:
        return "No active alerts for this state."
    
    alerts = []
    for feature in data["features"][:5]:
        props = feature["properties"]
        alerts.append(f"{props.get('event', 'Event')}: {props.get('headline', 'No details')}")
    return "\n".join(alerts)

@mcp.tool()
async def get_coordinates(city_name: str) -> str:
    """Get latitude/longitude for a city. Args: city_name (e.g. 'Cincinnati' or 'Miami, FL')"""
    # 1. Try the exact search first
    params = {'name': city_name, 'count': 1, 'format': 'json', 'language': 'en'}
    data = await make_request(GEO_API_BASE, params)
    
    # 2. Fallback: If no results and input has a comma, try just the city name.
    if (not data or not data.get('results')) and "," in city_name:
        simple_name = city_name.split(",")[0].strip()
        params['name'] = simple_name
        data = await make_request(GEO_API_BASE, params)

    if data and data.get('results'):
        result = data['results'][0]
        lat = result.get('latitude')
        lon = result.get('longitude')
        # Rounding helps NWS match grid points better
        return f"{round(lat, 4)},{round(lon, 4)}"
    else:
        return f"Error: Could not find coordinates for '{city_name}'."

@mcp.tool()
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get the weather forecast. Args: latitude, longitude"""
    # 1. Get Grid Point
    points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
    points_data = await make_request(points_url)
    
    if not points_data:
        return "Error: Could not find weather grid for this location. (NWS API might be busy)"

    # 2. Get Forecast URL
    forecast_url = points_data.get("properties", {}).get("forecast")
    if not forecast_url:
        return "Error: No forecast endpoint available."
        
    # 3. Get Forecast
    forecast_data = await make_request(forecast_url)
    if not forecast_data:
        return "Error: Could not fetch forecast data."
        
    periods = forecast_data.get("properties", {}).get("periods", [])
    if not periods:
        return "No forecast periods found."
        
    output = []
    for p in periods[:5]: 
        output.append(f"📅 {p.get('name')}: {p.get('detailedForecast')}")
        
    return "\n".join(output)

if __name__ == "__main__":
    import os
    # Force the app to listen on 0.0.0.0 (Public) and the correct PORT
    mcp.run(transport='sse', host='0.0.0.0', port=int(os.environ.get("PORT", 8080)))
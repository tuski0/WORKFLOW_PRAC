from fastmcp import FastMCP
import httpx

def register_weather_tools(mcp: FastMCP) -> None:
    """예산 및 금융 정산 관련 도구를 FastMCP에 등록"""

    @mcp.tool()
    async def get_weather(city: str) -> dict:
        """도시명을 받아 실시간 기상 데이터를 조회하고 강수 확률(%) 및 우천 여부를 반환"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                geo_res = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search"                    ,
                    params={
                        "name": city,
                        "count": 1,
                        "language": "ko"
                    }
                )
                geo_res.raise_for_status()
                results = geo_res.json().get("results") or []
                if not results:
                    return {"city": city, "condition": "CLEAR", "rain_probability": 0.0, "is_rainy": False}

                loc = results[0]
                weather_res = await client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": loc["latitude"],
                        "longitude": loc["longitude"],
                        "hourly" : "precipitation_probability",
                    },
                )
                weather_res.raise_for_status()
                hourly = weather_res.json().get("hourly", {})
                probabilities = hourly.get("precipitation_probability") or []
                rain_prob = float(next((value for value in probabilities if value is not None), 0.0))

                condition = "RAIN" if rain_prob >= 60.0 else "CLEAR"
                return {
                    "city": loc.get("name", city),
                    "condition": condition,
                    "rain_probability": rain_prob,
                    "is_rainy": rain_prob >= 60.0,
                }
        except Exception as exc:
            return {
                "error" : f"기상 조회 실패 : {str(exc)}",
                "condition" : "CLEAR",
                "rain_probability": 0.0,
                "is_rainy": False,
            }
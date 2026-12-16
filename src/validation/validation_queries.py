from geopy.adapters import AioHTTPAdapter
from geopy.geocoders import Nominatim


async def validate_city_geopy(user_input: str):
    async with Nominatim(
        user_agent="MyCisCityValidatorApp/1.0 (screenasol@gmail.com)",
        adapter_factory=AioHTTPAdapter,
        timeout=5,
    ) as geocoding:
        try:
            return await geocoding.geocode(
                user_input,
                exactly_one=True,
                language="ru",
                featuretype="settlement",
                addressdetails=True,
            )
        except Exception as e:
            print(f"Ошибка при обращении к geopy: {e}")
            return None
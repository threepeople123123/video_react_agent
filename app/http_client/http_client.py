import httpx
from httpx import Response
from app.common.config import settings


class AsyncHttpClient:

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.media.request_timeout),
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20
            )
        )

    async def post(self, url, data=None, headers=None)->Response:
        return  await self.client.post(
            url,
            json=data,
            headers=headers
        )


    async def get(self, url, params=None, headers=None):
        response = await self.client.get(
            url,
            params=params,
            headers=headers
        )
        response.raise_for_status()
        return response.json()

    async def close(self):
        await self.client.aclose()

class HttpClient:

    def __init__(self):
        self.client = httpx.Client(
            timeout=httpx.Timeout(settings.media.request_timeout),
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20
            )
        )

    def post(self, url, data=None, headers=None):
        return self.client.post(
            url,
            json=data,
            headers=headers
        )

    def get(self, url, params=None, headers=None):
        response = self.client.get(
            url,
            params=params,
            headers=headers
        )
        response.raise_for_status()
        return response.json()

    def close(self):
         self.client.close()
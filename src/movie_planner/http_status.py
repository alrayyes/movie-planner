"""HTTP status errors that can be shown to anyone."""

import httpx


def raise_for_status(response: httpx.Response) -> None:
    """`response.raise_for_status()`, without the URL's query in the message.

    OMDb and TMDb take the API key there, and the message gets printed.
    """
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        url = e.request.url.copy_with(query=None)
        raise httpx.HTTPStatusError(
            f"{response.status_code} {response.reason_phrase} from {url}",
            request=e.request,
            response=response,
        ) from None

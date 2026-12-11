from fastapi import HTTPException, Request


async def require_quota(request: Request, bucket: str, maximum: int) -> None:
    retry = await request.app.state.access_store.quota(bucket, maximum)
    if retry:
        request.state.security_event = "rate_limit"
        raise HTTPException(
            429, "Rate limit exceeded", headers={"Retry-After": str(retry)}
        )

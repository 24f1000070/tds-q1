import time
import uuid

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

# ---- Configuration -------------------------------------------------------

ALLOWED_ORIGIN = "https://dash-i6uz7k.example.com"
YOUR_EMAIL = "24f1000070@ds.study.iitm.ac.in"  # <-- replace with your actual logged-in email

app = FastAPI()


# ---- Custom CORS handling -------------------------------------------------
# We implement CORS manually (rather than starlette's CORSMiddleware) so we
# have exact control: ONLY the single allowed origin ever gets the
# Access-Control-Allow-Origin header, with no wildcard fallback, and
# preflights from any other origin get no ACAO header at all.

class StrictCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        origin = request.headers.get("origin")

        # Handle preflight requests directly.
        if request.method == "OPTIONS":
            requested_method = request.headers.get(
                "access-control-request-method", "GET"
            )
            requested_headers = request.headers.get(
                "access-control-request-headers", "*"
            )

            if origin == ALLOWED_ORIGIN:
                headers = {
                    "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
                    "Access-Control-Allow-Methods": requested_method or "GET, OPTIONS",
                    "Access-Control-Allow-Headers": requested_headers or "*",
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                }
                return JSONResponse(content={}, status_code=200, headers=headers)
            else:
                # No ACAO header at all for disallowed / missing origins.
                return JSONResponse(content={}, status_code=200)

        # Non-preflight requests: run the actual handler, then attach the
        # ACAO header only if the origin matches exactly.
        response = await call_next(request)
        if origin == ALLOWED_ORIGIN:
            response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
            response.headers["Vary"] = "Origin"
        return response


class TimingRequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.perf_counter()

        response = await call_next(request)

        elapsed = time.perf_counter() - start
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{max(elapsed, 0.0):.6f}"
        return response


# Order matters: middleware runs outermost-added-last. We want the request
# ID / timing headers on *every* response (including CORS preflights), so
# add timing first (outer), CORS second (inner) -> actually Starlette calls
# middleware in reverse order of addition (last added = outermost). We add
# TimingRequestIDMiddleware last so it wraps everything, guaranteeing the
# X-Request-ID / X-Process-Time headers appear on preflight responses too.
app.add_middleware(StrictCORSMiddleware)
app.add_middleware(TimingRequestIDMiddleware)


# ---- Endpoint --------------------------------------------------------------

@app.get("/stats")
def get_stats(values: str = Query(..., description="Comma-separated integers")):
    try:
        parsed = [int(v.strip()) for v in values.split(",") if v.strip() != ""]
    except ValueError:
        return JSONResponse(
            status_code=400,
            content={"error": "values must be a comma-separated list of integers"},
        )

    if not parsed:
        return JSONResponse(
            status_code=400,
            content={"error": "values must contain at least one integer"},
        )

    count = len(parsed)
    total = sum(parsed)
    minimum = min(parsed)
    maximum = max(parsed)
    mean = total / count

    return {
        "email": YOUR_EMAIL,
        "count": count,
        "sum": total,
        "min": minimum,
        "max": maximum,
        "mean": mean,
    }


@app.get("/")
def root():
    return {"status": "ok"}

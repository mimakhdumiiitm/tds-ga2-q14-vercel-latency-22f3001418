from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import json
import os
import math

# ========================================
# CREATE APP
# ========================================
app = FastAPI()

# ========================================
# CORS - Allow anyone to call this API
# ========================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=86400,
)

# ========================================
# LOAD DATA FILE
# ========================================
# api/index.py -> go up one level (..) -> project root -> q-vercel-latency.json
DATA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "q-vercel-latency.json"
)

with open(DATA_PATH, "r") as f:
    TELEMETRY_DATA = json.load(f)


# ========================================
# HELPER: 95th Percentile
# ========================================
def calculate_p95(values):
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    index = 0.95 * (n - 1)
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return sorted_vals[lower]
    fraction = index - lower
    return sorted_vals[lower] + (sorted_vals[upper] - sorted_vals[lower]) * fraction


# ========================================
# OPTIONS handler for CORS preflight
# ========================================
@app.options("/api")
@app.options("/api/")
@app.options("/api/{path:path}")
async def options_handler():
    return JSONResponse(
        content={},
        status_code=200,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Requested-With",
            "Access-Control-Max-Age": "86400",
        },
    )


# ========================================
# MAIN POST ENDPOINT
# ========================================
@app.post("/api")
@app.post("/api/")
async def analyze_latency(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"error": "Invalid JSON body"},
            headers={"Access-Control-Allow-Origin": "*"},
        )

    regions = body.get("regions", [])
    threshold_ms = body.get("threshold_ms", 180)

    result = {}

    for region in regions:
        region_key = region.lower().strip()

        # Filter records for this region
        region_records = [
            r for r in TELEMETRY_DATA
            if r.get("region", "").lower().strip() == region_key
        ]

        if not region_records:
            result[region] = {
                "avg_latency": 0,
                "p95_latency": 0,
                "avg_uptime": 0,
                "breaches": 0,
            }
            continue

        # Get latency and uptime lists
        latencies = [r["latency_ms"] for r in region_records]
        uptimes = [r["uptime_pct"] for r in region_records]

        # Calculate metrics
        avg_latency = sum(latencies) / len(latencies)
        p95_latency = calculate_p95(latencies)
        avg_uptime = sum(uptimes) / len(uptimes)
        breaches = sum(1 for lat in latencies if lat > threshold_ms)

        result[region] = {
            "avg_latency": round(avg_latency, 2),
            "p95_latency": round(p95_latency, 2),
            "avg_uptime": round(avg_uptime, 2),
            "breaches": breaches,
        }

        # --- Return the response ---
    return JSONResponse(
        content={"regions": result},
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        },
    )
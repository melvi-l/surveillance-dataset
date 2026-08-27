#!/usr/bin/env python3
import os
import sqlite3

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

DB_PATH = os.environ.get("CAMERAS_DB", "cameras.db")

app = FastAPI(
    title="Camera Map API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def validate_bbox(west, south, east, north):
    if not -180 <= west <= 180:
        raise HTTPException(400, "Invalid west longitude")

    if not -180 <= east <= 180:
        raise HTTPException(400, "Invalid east longitude")

    if not -90 <= south <= 90:
        raise HTTPException(400, "Invalid south latitude")

    if not -90 <= north <= 90:
        raise HTTPException(400, "Invalid north latitude")

    if west >= east:
        raise HTTPException(400, "west must be smaller than east")

    if south >= north:
        raise HTTPException(400, "south must be smaller than north")


@app.get("/api/cameras")
def get_cameras(
    west: float,
    south: float,
    east: float,
    north: float,
    operator_type: str | None = Query(default=None),
    zone: str | None = Query(default=None),
    limit: int = Query(default=5000, ge=1, le=20000),
):
    validate_bbox(west, south, east, north)

    if operator_type not in (None, "public", "private"):
        raise HTTPException(
            400,
            "operator_type must be public or private",
        )

    sql = """
        SELECT
            c.id,
            c.source_id,
            c.lon,
            c.lat,
            c.angle,
            c.direction,
            c.apparence,
            c.title,
            c.description,
            c.operator_type,
            o.normalized_name AS operator_name,
            z.name AS zone
        FROM camera_rtree AS r
        JOIN camera AS c
            ON c.id = r.id
        LEFT JOIN operator AS o
            ON o.id = c.operator_id
        LEFT JOIN zone AS z
            ON z.id = c.zone_id
        WHERE r.max_lon >= ?
          AND r.min_lon <= ?
          AND r.max_lat >= ?
          AND r.min_lat <= ?
    """

    params = [
        west,
        east,
        south,
        north,
    ]

    if operator_type is not None:
        sql += """
          AND c.operator_type = ?
        """
        params.append(operator_type)

    if zone is not None:
        sql += """
          AND z.name = ?
        """
        params.append(zone)

    sql += """
        LIMIT ?
    """

    params.append(limit)

    with connect_db() as conn:
        rows = conn.execute(
            sql,
            params,
        ).fetchall()

    features = []

    for row in rows:
        features.append(
            {
                "type": "Feature",
                "id": row["id"],
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        row["lon"],
                        row["lat"],
                    ],
                },
                "properties": {
                    "source_id": row["source_id"],
                    "angle": row["angle"],
                    "direction": row["direction"],
                    "apparence": row["apparence"],
                    "title": row["title"],
                    "description": row["description"],
                    "operator_name": row["operator_name"],
                    "operator_type": row["operator_type"],
                    "zone": row["zone"],
                },
            }
        )

    return {
        "type": "FeatureCollection",
        "features": features,
    }


@app.get("/api/cameras/{camera_id}")
def get_camera(camera_id: int):
    with connect_db() as conn:
        row = conn.execute(
            """
            SELECT
                c.id,
                c.source_id,
                c.lon,
                c.lat,
                c.angle,
                c.direction,
                c.apparence,
                c.title,
                c.description,
                c.operator_type,
                o.normalized_name AS operator_name,
                z.name AS zone
            FROM camera AS c
            LEFT JOIN operator AS o
                ON o.id = c.operator_id
            LEFT JOIN zone AS z
                ON z.id = c.zone_id
            WHERE c.id = ?
            """,
            (camera_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(404, "Camera not found")

    return {
        "type": "Feature",
        "id": row["id"],
        "geometry": {
            "type": "Point",
            "coordinates": [
                row["lon"],
                row["lat"],
            ],
        },
        "properties": {
            "source_id": row["source_id"],
            "angle": row["angle"],
            "direction": row["direction"],
            "apparence": row["apparence"],
            "title": row["title"],
            "description": row["description"],
            "operator_name": row["operator_name"],
            "operator_type": row["operator_type"],
            "zone": row["zone"],
        },
    }


@app.get("/api/health")
def health():
    with connect_db() as conn:
        camera_count = conn.execute(
            "SELECT COUNT(*) FROM camera"
        ).fetchone()[0]

    return {
        "status": "ok",
        "cameras": camera_count,
    }

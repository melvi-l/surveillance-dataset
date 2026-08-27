#!/usr/bin/env python3

import argparse
import html
import json
import re
import sqlite3
import unicodedata


def clean_text(value):
    if value is None:
        return None

    value = html.unescape(str(value)).strip()

    if not value:
        return None

    return value


def normalize_text(value):
    value = clean_text(value)

    if value is None:
        return None

    value = unicodedata.normalize("NFKC", value)
    value = value.casefold()
    value = re.sub(r"\s+", " ", value)

    return value


def parse_optional_number(value):
    if value is None:
        return None

    value = str(value).strip()

    if value in ("", "-1"):
        return None

    return float(value)


def parse_operator_type(value):
    value = clean_text(value)

    if value is None:
        return None

    value = value.casefold()

    if value not in ("public", "private"):
        raise ValueError(f"Invalid operator type: {value}")

    return value


def get_or_create_operator(conn, op_name):
    normalized_name = normalize_text(op_name)

    if normalized_name is None:
        return None

    row = conn.execute(
        """
        SELECT id
        FROM operator
        WHERE normalized_name = ?
        LIMIT 1
        """,
        (normalized_name,),
    ).fetchone()

    if row is not None:
        return row[0]

    cursor = conn.execute(
        """
        INSERT INTO operator (
            normalized_name
        )
        VALUES (?)
        """,
        (normalized_name,),
    )

    return cursor.lastrowid


def get_or_create_zone(conn, zone_name):
    zone_name = normalize_text(zone_name)

    if zone_name is None:
        return None

    row = conn.execute(
        """
        SELECT id
        FROM zone
        WHERE name = ?
        LIMIT 1
        """,
        (zone_name,),
    ).fetchone()

    if row is not None:
        return row[0]

    cursor = conn.execute(
        """
        INSERT INTO zone (name)
        VALUES (?)
        """,
        (zone_name,),
    )

    return cursor.lastrowid


def import_feature(conn, feature):
    if feature.get("type") != "Feature":
        raise ValueError("Expected a GeoJSON Feature")

    geometry = feature.get("geometry")

    if geometry is None:
        raise ValueError("Missing geometry")

    if geometry.get("type") != "Point":
        raise ValueError(
            f"Unsupported geometry type: {geometry.get('type')}"
        )

    coordinates = geometry.get("coordinates")

    if not isinstance(coordinates, list) or len(coordinates) < 2:
        raise ValueError("Invalid Point coordinates")

    lon = float(coordinates[0])
    lat = float(coordinates[1])

    if not -180 <= lon <= 180:
        raise ValueError(f"Invalid longitude: {lon}")

    if not -90 <= lat <= 90:
        raise ValueError(f"Invalid latitude: {lat}")

    properties = feature.get("properties") or {}

    source_id = clean_text(properties.get("id_camera"))

    if source_id is None:
        raise ValueError("Missing id_camera")

    angle = parse_optional_number(
        properties.get("angle")
    )

    direction = parse_optional_number(
        properties.get("direction")
    )

    if angle is not None and not 0 <= angle <= 360:
        raise ValueError(
            f"Invalid angle {angle} for camera {source_id}"
        )

    if direction is not None and not 0 <= direction <= 360:
        raise ValueError(
            f"Invalid direction {direction} for camera {source_id}"
        )

    operator_type = parse_operator_type(
        properties.get("op_type")
    )

    zone_id = get_or_create_zone(
        conn,
        properties.get("zone"),
    )

    operator_id = get_or_create_operator(
        conn,
        properties.get("op_name"),
    )

    conn.execute(
        """
        INSERT INTO camera (
            source_id,
            lon,
            lat,
            angle,
            direction,
            apparence,
            title,
            description,
            zone_id,
            operator_id,
            operator_type
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(source_id) DO UPDATE SET
            lon = excluded.lon,
            lat = excluded.lat,
            angle = excluded.angle,
            direction = excluded.direction,
            apparence = excluded.apparence,
            title = excluded.title,
            description = excluded.description,
            zone_id = excluded.zone_id,
            operator_id = excluded.operator_id,
            operator_type = excluded.operator_type
        """,
        (
            source_id,
            lon,
            lat,
            angle,
            direction,
            clean_text(properties.get("apparence")),
            clean_text(properties.get("title")),
            clean_text(properties.get("description")),
            zone_id,
            operator_id,
            operator_type,
        ),
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "geojson",
        help="Input GeoJSON FeatureCollection",
    )

    parser.add_argument(
        "database",
        help="SQLite database",
    )

    args = parser.parse_args()

    with open(
        args.geojson,
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    if data.get("type") != "FeatureCollection":
        raise ValueError(
            "Expected a GeoJSON FeatureCollection"
        )

    features = data.get("features")

    if not isinstance(features, list):
        raise ValueError(
            "FeatureCollection.features must be an array"
        )

    conn = sqlite3.connect(args.database)

    try:
        conn.execute(
            "PRAGMA foreign_keys = ON"
        )

        conn.execute("BEGIN")

        for index, feature in enumerate(features):
            try:
                import_feature(
                    conn,
                    feature,
                )

            except Exception as exc:
                properties = (
                    feature.get("properties", {})
                    if isinstance(feature, dict)
                    else {}
                )

                camera_id = properties.get(
                    "id_camera"
                )

                raise RuntimeError(
                    f"Feature #{index}, "
                    f"id_camera={camera_id}: {exc}"
                ) from exc

        conn.commit()

        camera_count = conn.execute(
            "SELECT COUNT(*) FROM camera"
        ).fetchone()[0]

        rtree_count = conn.execute(
            "SELECT COUNT(*) FROM camera_rtree"
        ).fetchone()[0]

        operator_count = conn.execute(
            "SELECT COUNT(*) FROM operator"
        ).fetchone()[0]

        zone_count = conn.execute(
            "SELECT COUNT(*) FROM zone"
        ).fetchone()[0]

        public_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM camera
            WHERE operator_type = 'public'
            """
        ).fetchone()[0]

        private_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM camera
            WHERE operator_type = 'private'
            """
        ).fetchone()[0]

        unknown_operator_type_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM camera
            WHERE operator_type IS NULL
            """
        ).fetchone()[0]

        unknown_operator_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM camera
            WHERE operator_id IS NULL
            """
        ).fetchone()[0]

        print(
            f"Input features: {len(features)}"
        )
        print(
            f"Cameras: {camera_count}"
        )
        print(
            f"RTree entries: {rtree_count}"
        )
        print(
            f"Operators: {operator_count}"
        )
        print(
            f"Zones: {zone_count}"
        )
        print(
            f"Public cameras: {public_count}"
        )
        print(
            f"Private cameras: {private_count}"
        )
        print(
            "Unknown operator type: "
            f"{unknown_operator_type_count}"
        )
        print(
            "Unknown operator: "
            f"{unknown_operator_count}"
        )

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    main()

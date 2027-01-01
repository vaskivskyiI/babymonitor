import io
import sqlite3

from PIL import Image


def jpeg(taken=None, size=(3000, 2000), color=(200, 90, 40)):
    img, buf = Image.new("RGB", size, color), io.BytesIO()
    exif = Image.Exif()
    if taken:
        exif[0x0132] = taken
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def upload(c, body, name="a.jpg"):
    return c.post("/api/media", content=body, headers={"X-Filename": name})


OLD_SCHEMA = """
CREATE TABLE people (id INTEGER PRIMARY KEY, name VARCHAR(64), color VARCHAR(16), sort_order INTEGER, created_at DATETIME);
CREATE TABLE settings (key VARCHAR(128) PRIMARY KEY, value JSON);
CREATE TABLE custom_chore_types (key VARCHAR(64) PRIMARY KEY, label VARCHAR(128), icon VARCHAR(16), fields_json JSON, interval_minutes INTEGER, created_at DATETIME);
CREATE TABLE events (id INTEGER PRIMARY KEY, chore_type VARCHAR(64), timestamp DATETIME, created_at DATETIME, updated_at DATETIME, data JSON, notes TEXT);
INSERT INTO people VALUES (1,'Ann','#123456',0,'2026-01-01 00:00:00.000000');
INSERT INTO settings VALUES ('profile','{"name":"Mia","birth_date":"2026-01-10","birth_weight_g":3000,"timezone":"Europe/Kyiv"}');
INSERT INTO settings VALUES ('interval:feeding','{"interval_minutes":200}');
INSERT INTO custom_chore_types VALUES ('vitamin_d','Vitamin D','☀️','[]',NULL,'2026-01-01 00:00:00.000000');
INSERT INTO events VALUES (1,'weight','2026-01-11 08:00:00.000000','2026-01-11 08:00:00.000000','2026-01-11 08:00:00.000000','{"weight_g":3000}',NULL);
INSERT INTO events VALUES (2,'vitamin_d','2026-01-12 08:00:00.000000','2026-01-12 08:00:00.000000','2026-01-12 08:00:00.000000','{}','morning');
INSERT INTO events VALUES (3,'weight','2026-06-20 08:00:00.000000','2026-06-20 08:00:00.000000','2026-06-20 08:00:00.000000','{"weight_g":6100}',NULL);
INSERT INTO events VALUES (4,'sleep','2026-06-20 20:00:00.000000','2026-06-20 20:00:00.000000','2026-06-20 20:00:00.000000','{"ended_at":"2026-06-21T04:00:00+00:00","duration_minutes":480}',NULL);
"""


def old_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(OLD_SCHEMA)
    conn.commit()
    conn.close()

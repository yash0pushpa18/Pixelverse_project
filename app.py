"""
PixelVerse – Gaming & Entertainment Discovery Platform
DSA Project: Graph BFS Recommendations + Heap Priority Queue
Rayat Bahra University · CSE III Year · 2026–27
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3
import heapq
from collections import deque, defaultdict
import os
import re
from datetime import datetime
from seed_data import get_all_titles

app = Flask(__name__)
app.secret_key = "pixelverse_dsa_secret_2026"
DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pixelverse.db")

# --------------------------- Database Helpers ---------------------------

def get_db():
    conn = sqlite3.connect(DATABASE, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn



def ensure_local_posters():
    """Create a local SVG poster for every title and point image_url at it."""
    import html as html_mod
    poster_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "images", "posters")
    os.makedirs(poster_dir, exist_ok=True)
    conn = get_db()
    rows = conn.execute("SELECT id, name, type, rating FROM titles").fetchall()
    colors = {
        "game": ("#0d2818", "#1a5c3a", "#00c853"),
        "movie": ("#2a1508", "#5c3010", "#ff6b35"),
        "series": ("#0a1f2e", "#0d4a6e", "#00b4d8"),
    }
    for row in rows:
        id_, name, typ, rating = row["id"], row["name"], row["type"], row["rating"]
        bg, mid, accent = colors.get(typ, ("#14141f", "#2a2a3a", "#7c5cff"))
        words = (name or "").split()
        line1, line2 = name or "", ""
        if len(line1) > 18:
            mid_i = max(1, len(words) // 2)
            line1 = " ".join(words[:mid_i])
            line2 = " ".join(words[mid_i:])
        line1 = html_mod.escape((line1 or "")[:22])
        line2 = html_mod.escape((line2 or "")[:22])
        typ_l = html_mod.escape((typ or "").upper())
        rat = f"★ {rating}" if rating else ""
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="300" height="450" viewBox="0 0 300 450">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{mid}"/><stop offset="100%" stop-color="{bg}"/></linearGradient></defs>
<rect width="300" height="450" fill="url(#g)"/>
<rect x="0" y="0" width="300" height="6" fill="{accent}"/>
<text x="16" y="36" fill="{accent}" font-family="Arial,Helvetica,sans-serif" font-size="13" font-weight="700">{typ_l}</text>
<text x="284" y="36" fill="#ffffff" font-family="Arial,Helvetica,sans-serif" font-size="13" font-weight="700" text-anchor="end">{rat}</text>
<text x="150" y="205" fill="#ffffff" font-family="Arial,Helvetica,sans-serif" font-size="20" font-weight="800" text-anchor="middle">{line1}</text>
<text x="150" y="232" fill="#ffffff" font-family="Arial,Helvetica,sans-serif" font-size="20" font-weight="800" text-anchor="middle">{line2}</text>
<rect x="110" y="255" width="80" height="3" fill="{accent}" opacity="0.9"/>
<text x="150" y="420" fill="#ffffff" font-family="Arial,Helvetica,sans-serif" font-size="11" opacity="0.45" text-anchor="middle">PIXELVERSE</text>
</svg>"""
        jpg_path = os.path.join(poster_dir, f"{id_}.jpg")
        svg_path = os.path.join(poster_dir, f"{id_}.svg")
        if os.path.exists(jpg_path):
            url = f"/static/images/posters/{id_}.jpg"
        else:
            if not os.path.exists(svg_path):
                with open(svg_path, "w", encoding="utf-8") as f:
                    f.write(svg)
            url = f"/static/images/posters/{id_}.svg"
        conn.execute("UPDATE titles SET image_url=? WHERE id=?", (url, id_))
    conn.commit()
    conn.close()


def init_db(force_reseed=False):
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS titles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('game', 'movie', 'series')),
            genre TEXT,
            description TEXT,
            year INTEGER,
            rating REAL DEFAULT 0.0,
            image_url TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS relations (
            title_id INTEGER,
            related_id INTEGER,
            PRIMARY KEY (title_id, related_id),
            FOREIGN KEY (title_id) REFERENCES titles(id),
            FOREIGN KEY (related_id) REFERENCES titles(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title_id INTEGER UNIQUE,
            status TEXT NOT NULL CHECK(status IN ('want_to', 'currently', 'completed')),
            priority INTEGER DEFAULT 5 CHECK(priority BETWEEN 1 AND 10),
            notes TEXT,
            added_at TEXT,
            FOREIGN KEY (title_id) REFERENCES titles(id)
        )
    """)

    cols = [r[1] for r in c.execute("PRAGMA table_info(titles)").fetchall()]
    if "image_url" not in cols:
        c.execute("ALTER TABLE titles ADD COLUMN image_url TEXT")

    count = c.execute("SELECT COUNT(*) FROM titles").fetchone()[0]
    if force_reseed or count < 100:
        c.execute("DELETE FROM relations")
        c.execute("DELETE FROM library")
        c.execute("DELETE FROM titles")
        seed_data(c)
        conn.commit()
    conn.close()


def seed_data(c):
    titles = get_all_titles()
    c.executemany(
        "INSERT INTO titles (name, type, genre, description, year, rating, image_url) VALUES (?, ?, ?, ?, ?, ?, ?)",
        titles,
    )

    rows = c.execute("SELECT id, name, type, genre FROM titles").fetchall()
    id_by_name = {r["name"]: r["id"] for r in rows}
    by_genre = defaultdict(list)
    by_type = defaultdict(list)
    for r in rows:
        by_genre[r["genre"]].append(r["id"])
        by_type[r["type"]].append(r["id"])

    relations = set()

    # Same-genre edges (limited degree)
    for genre, ids in by_genre.items():
        for i in range(len(ids)):
            for j in range(i + 1, min(i + 4, len(ids))):
                relations.add((ids[i], ids[j]))
                relations.add((ids[j], ids[i]))

    # Cross-type thematic links
    thematic = [
        ("The Witcher 3: Wild Hunt", "The Witcher"),
        ("The Last of Us Part I", "The Last of Us"),
        ("The Last of Us Part II", "The Last of Us"),
        ("Elden Ring", "Game of Thrones"),
        ("Cyberpunk 2077", "The Matrix"),
        ("Cyberpunk 2077", "Blade Runner 2049"),
        ("Red Dead Redemption 2", "Fallout"),
        ("God of War Ragnarök", "The Witcher"),
        ("Baldur's Gate 3", "Game of Thrones"),
        ("Spider-Man: Across the Spider-Verse", "Everything Everywhere All at Once"),
        ("Inception", "Everything Everywhere All at Once"),
        ("Interstellar", "Dune: Part Two"),
        ("The Dark Knight", "Avengers: Endgame"),
        ("Stranger Things", "The Last of Us"),
        ("Arcane", "League of Legends"),
        ("Hades", "God of War Ragnarök"),
        ("Stardew Valley", "Minecraft"),
        ("Fallout", "Cyberpunk 2077"),
        ("Shogun", "Game of Thrones"),
        ("House of the Dragon", "Game of Thrones"),
        ("Severance", "The Matrix"),
        ("Oppenheimer", "Interstellar"),
        ("Parasite", "Everything Everywhere All at Once"),
        ("Breaking Bad", "Better Call Saul"),
        ("The Sopranos", "The Wire"),
        ("Band of Brothers", "The Pacific"),
        ("Avatar: The Last Airbender", "The Legend of Korra"),
        ("Attack on Titan", "Demon Slayer"),
        ("Death Note", "Monster"),
        ("The Boys", "Invincible"),
        ("Dark", "Steins;Gate"),
        ("Westworld", "Ex Machina"),
        ("The Mandalorian", "Andor"),
        ("Loki", "WandaVision"),
        ("Daredevil", "The Punisher"),
        ("Peaky Blinders", "Narcos"),
        ("Mindhunter", "True Detective"),
        ("Chernobyl", "Band of Brothers"),
        ("Succession", "The Crown"),
        ("The Bear", "Ted Lasso"),
        ("Fleabag", "Normal People"),
        ("The Haunting of Hill House", "Midnight Mass"),
        ("From", "Yellowjackets"),
        ("Silo", "3 Body Problem"),
        ("The Expanse", "Foundation"),
        ("Rick and Morty", "BoJack Horseman"),
        ("Fullmetal Alchemist: Brotherhood", "Hunter x Hunter"),
        ("Vinland Saga", "Attack on Titan"),
        ("Cowboy Bebop", "Neon Genesis Evangelion"),
        ("Dune: Part Two", "Dune"),
        ("Blade Runner 2049", "Blade Runner"),
        ("The Godfather Part II", "The Godfather"),
        ("The Empire Strikes Back", "Star Wars"),
        ("Return of the Jedi", "The Empire Strikes Back"),
        ("Aliens", "Alien"),
        ("Terminator 2: Judgment Day", "The Terminator"),
        ("Kill Bill: Vol. 2", "Kill Bill: Vol. 1"),
        ("Spider-Man: Into the Spider-Verse", "Spider-Man: Across the Spider-Verse"),
        ("Horizon Forbidden West", "Horizon Zero Dawn"),
        ("The Last of Us Part II", "The Last of Us Part I"),
        ("Hades II", "Hades"),
        ("Ori and the Will of the Wisps", "Ori and the Blind Forest"),
        ("Hollow Knight: Silksong", "Hollow Knight"),
        ("Persona 5 Royal", "Undertale"),
        ("Disco Elysium", "Baldur's Gate 3"),
        ("Outer Wilds", "No Man's Sky"),
        ("Portal 2", "Half-Life 2"),
        ("Half-Life: Alyx", "Half-Life 2"),
        ("DOOM Eternal", "DOOM (2016)"),
        ("Resident Evil 4 Remake", "Resident Evil Village"),
        ("Silent Hill 2 Remake", "Alan Wake 2"),
        ("Control", "Alan Wake 2"),
        ("It Takes Two", "A Way Out"),
        ("Ghost of Tsushima", "Sekiro: Shadows Die Twice"),
        ("Bloodborne", "Dark Souls III"),
        ("Sekiro: Shadows Die Twice", "Elden Ring"),
        ("Monster Hunter Wilds", "Monster Hunter: World"),
        ("Street Fighter 6", "Tekken 8"),
        ("Forza Horizon 5", "Gran Turismo 7"),
        ("Factorio", "Satisfactory"),
        ("RimWorld", "Dwarf Fortress"),
        ("Subnautica", "No Man's Sky"),
        ("Valheim", "Grounded"),
        ("Phasmophobia", "Lethal Company"),
        ("Helldivers 2", "Deep Rock Galactic"),
        ("Left 4 Dead 2", "Back 4 Blood"),
        ("Final Fantasy XIV", "World of Warcraft"),
        ("Path of Exile 2", "Diablo IV"),
        ("Last Epoch", "Grim Dawn"),
    ]

    for a, b in thematic:
        if a in id_by_name and b in id_by_name:
            relations.add((id_by_name[a], id_by_name[b]))
            relations.add((id_by_name[b], id_by_name[a]))

    # Same-type random-ish extra links for denser graph
    for t, ids in by_type.items():
        for i in range(0, len(ids) - 1, 3):
            relations.add((ids[i], ids[i + 1]))
            relations.add((ids[i + 1], ids[i]))

    c.executemany(
        "INSERT OR IGNORE INTO relations (title_id, related_id) VALUES (?, ?)",
        list(relations),
    )


# --------------------------- DSA: Graph BFS ---------------------------

def build_graph(conn):
    graph = defaultdict(list)
    rows = conn.execute("SELECT title_id, related_id FROM relations").fetchall()
    for r in rows:
        graph[r["title_id"]].append(r["related_id"])
    return graph


def bfs_recommendations(start_id, graph, exclude=None, max_results=8):
    """BFS from start_id. Returns ordered list of related title ids."""
    if exclude is None:
        exclude = set()
    visited = {start_id}
    q = deque([start_id])
    results = []

    while q and len(results) < max_results:
        node = q.popleft()
        for nei in graph.get(node, []):
            if nei not in visited and nei not in exclude:
                visited.add(nei)
                results.append(nei)
                q.append(nei)
                if len(results) >= max_results:
                    break
    return results


# --------------------------- DSA: Priority Queue (Heap) ---------------------------

def get_next_priority(conn):
    """Max-heap by priority (via negative). Peek highest unfinished title."""
    rows = conn.execute("""
        SELECT l.*, t.name, t.type, t.genre, t.year, t.rating, t.image_url
        FROM library l
        JOIN titles t ON l.title_id = t.id
        WHERE l.status IN ('want_to', 'currently')
    """).fetchall()

    heap = []
    for r in rows:
        status_boost = 0 if r["status"] == "currently" else 1
        heapq.heappush(heap, (-r["priority"], status_boost, r["title_id"], dict(r)))

    if not heap:
        return None
    _, _, _, item = heap[0]
    return item


# --------------------------- AI Chat Helper ---------------------------


def chat_recommend(message, conn):
    """Smarter rule-based recommendation engine."""
    msg = (message or "").lower().strip()
    if not msg:
        return "Tell me a genre, a mood, or a title you like — e.g. \"sci-fi games\", \"movies like Inception\", \"best fantasy series\"."

    graph = build_graph(conn)
    all_titles = conn.execute(
        "SELECT id, name, type, genre, rating, year, description FROM titles"
    ).fetchall()

    # --- type preference ---
    type_pref = None
    if any(w in msg for w in ("game", "games", "gaming", "play", "playing")):
        type_pref = "game"
    elif any(w in msg for w in ("movie", "movies", "film", "films", "cinema")):
        type_pref = "movie"
    elif any(w in msg for w in ("series", "show", "shows", "tv", "web series", "anime", "season")):
        type_pref = "series"

    # --- genre / mood keywords (matched against genre + description + name) ---
    genre_map = {
        "action": ["action", "fight", "combat", "adventure", "shooter", "fps"],
        "rpg": ["rpg", "role-playing", "role playing", "jrpg", "crpg"],
        "horror": ["horror", "scary", "creepy", "terror", "zombie"],
        "sci-fi": ["sci-fi", "scifi", "science fiction", "space", "cyberpunk", "future", "dystopia", "alien"],
        "fantasy": ["fantasy", "magic", "dragon", "medieval", "sword", "wizard", "elf"],
        "comedy": ["comedy", "funny", "laugh", "humor", "humour", "sitcom"],
        "crime": ["crime", "thriller", "detective", "mystery", "noir", "heist"],
        "drama": ["drama", "emotional", "serious", "tearjerker"],
        "animation": ["animation", "anime", "cartoon", "animated"],
        "romance": ["romance", "romantic", "love story", "love"],
        "war": ["war", "military", "ww2", "battlefield"],
        "sports": ["sports", "racing", "football", "soccer", "basketball"],
        "survival": ["survival", "craft", "survive", "zombie"],
        "open-world": ["open world", "open-world", "sandbox"],
        "superhero": ["superhero", "marvel", "dc", "batman", "spider-man", "avengers"],
    }

    detected_genres = []
    for g, keys in genre_map.items():
        if any(k in msg for k in keys):
            detected_genres.append(g)

    # --- find mentioned title (longest name first for better matches) ---
    mentioned = None
    sorted_titles = sorted(all_titles, key=lambda t: len(t["name"]), reverse=True)
    for t in sorted_titles:
        name_l = t["name"].lower()
        if len(name_l) >= 4 and name_l in msg:
            mentioned = t
            break
        # distinctive multi-word match
        parts = [w for w in name_l.replace(":", " ").split() if len(w) > 3]
        if len(parts) >= 2 and all(p in msg for p in parts[:2]):
            mentioned = t
            break

    exclude = {r["title_id"] for r in conn.execute(
        "SELECT title_id FROM library WHERE status='completed'"
    ).fetchall()}

    suggestions = []
    reply_intro = ""

    # 1) "like X" / mentioned title → BFS related
    if mentioned:
        rec_ids = bfs_recommendations(mentioned["id"], graph, exclude, max_results=8)
        if rec_ids:
            ph = ",".join("?" * len(rec_ids))
            rows = conn.execute(f"SELECT * FROM titles WHERE id IN ({ph})", rec_ids).fetchall()
            order = {i: n for n, i in enumerate(rec_ids)}
            suggestions = sorted(rows, key=lambda x: order.get(x["id"], 999))
        if type_pref:
            suggestions = [s for s in suggestions if s["type"] == type_pref] or suggestions
        reply_intro = f"Because you mentioned **{mentioned['name']}**, here are related titles from the graph:"
        if not suggestions:
            # fallback: same genre as mentioned
            suggestions = conn.execute(
                "SELECT * FROM titles WHERE genre LIKE ? AND id != ? ORDER BY rating DESC LIMIT 8",
                (f"%{(mentioned['genre'] or '').split()[0]}%", mentioned["id"]),
            ).fetchall()
            reply_intro = f"Here are other titles close to **{mentioned['name']}** ({mentioned['genre']}):"

    # 2) genre / type filters
    if not suggestions:
        candidates = list(all_titles)
        if type_pref:
            candidates = [t for t in candidates if t["type"] == type_pref]
        if detected_genres:
            def score(t):
                blob = f"{t['genre'] or ''} {t['description'] or ''} {t['name'] or ''}".lower()
                return sum(1 for g in detected_genres if g in blob or any(k in blob for k in genre_map[g]))
            candidates = [t for t in candidates if score(t) > 0]
            candidates.sort(key=lambda t: (-score(t), -(t["rating"] or 0)))
        else:
            candidates.sort(key=lambda t: -(t["rating"] or 0))
        suggestions = [t for t in candidates if t["id"] not in exclude][:8]

        if type_pref and detected_genres:
            label = "series" if type_pref == "series" else (type_pref + "s" if type_pref else "titles")
            reply_intro = f"Top **{detected_genres[0]}** {label} from the catalogue:"
        elif type_pref:
            reply_intro = f"Here are highly rated **{type_pref}s**:"
        elif detected_genres:
            reply_intro = f"Mood: **{detected_genres[0]}**. These fit well:"
        else:
            reply_intro = "Here are some standout titles. Tell me a genre or a title you like for better matches:"

    if not suggestions:
        return (
            "I couldn't find a strong match in the catalogue. "
            "Try: \"sci-fi movies\", \"RPG games\", \"series like Breaking Bad\", or a title name."
        )

    lines = [reply_intro, ""]
    for s in suggestions[:6]:
        lines.append(
            f"• **{s['name']}** ({s['type']}, {s['year']}) – {s['genre']} · {s['rating']}/10"
        )
        if s["description"]:
            lines.append(f"  _{s['description'][:90]}_")
    lines.append("")
    lines.append("Say a title name for more like it, or try another genre.")
    return "\n".join(lines)


# --------------------------- Routes ---------------------------

@app.route("/")
def index():
    conn = get_db()
    featured = conn.execute(
        """SELECT * FROM titles
           ORDER BY
             CASE WHEN image_url LIKE '%tmdb%' OR image_url LIKE '%steamstatic%' THEN 0 ELSE 1 END,
             CASE WHEN type IN ('movie','series') THEN 0 ELSE 1 END,
             rating DESC
           LIMIT 12"""
    ).fetchall()
    games = conn.execute(
        "SELECT * FROM titles WHERE type='game' ORDER BY rating DESC LIMIT 10"
    ).fetchall()
    movies = conn.execute(
        "SELECT * FROM titles WHERE type='movie' ORDER BY rating DESC LIMIT 10"
    ).fetchall()
    series = conn.execute(
        "SELECT * FROM titles WHERE type='series' ORDER BY rating DESC LIMIT 10"
    ).fetchall()
    next_item = get_next_priority(conn)
    lib_count = conn.execute("SELECT COUNT(*) FROM library").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM titles").fetchone()[0]
    conn.close()
    return render_template(
        "index.html",
        featured=featured,
        games=games,
        movies=movies,
        series=series,
        next_item=next_item,
        lib_count=lib_count,
        total=total,
    )


@app.route("/catalogue")
def catalogue():
    type_filter = request.args.get("type", "")
    page = max(1, int(request.args.get("page", 1)))
    per_page = 24
    offset = (page - 1) * per_page

    conn = get_db()
    if type_filter in ("game", "movie", "series"):
        total = conn.execute(
            "SELECT COUNT(*) FROM titles WHERE type=?", (type_filter,)
        ).fetchone()[0]
        items = conn.execute(
            "SELECT * FROM titles WHERE type=? ORDER BY rating DESC LIMIT ? OFFSET ?",
            (type_filter, per_page, offset),
        ).fetchall()
    else:
        total = conn.execute("SELECT COUNT(*) FROM titles").fetchone()[0]
        items = conn.execute(
            "SELECT * FROM titles ORDER BY rating DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        ).fetchall()
    conn.close()

    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "catalogue.html",
        items=items,
        type_filter=type_filter,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.route("/library")
def library():
    conn = get_db()
    items = conn.execute("""
        SELECT l.*, t.name, t.type, t.genre, t.year, t.rating, t.description, t.image_url
        FROM library l
        JOIN titles t ON l.title_id = t.id
        ORDER BY
            CASE l.status WHEN 'currently' THEN 0 WHEN 'want_to' THEN 1 ELSE 2 END,
            l.priority DESC
    """).fetchall()
    next_item = get_next_priority(conn)
    conn.close()
    return render_template("library.html", items=items, next_item=next_item)


@app.route("/title/<int:title_id>")
def title_detail(title_id):
    conn = get_db()
    title = conn.execute("SELECT * FROM titles WHERE id=?", (title_id,)).fetchone()
    if not title:
        conn.close()
        return redirect(url_for("index"))

    lib = conn.execute("SELECT * FROM library WHERE title_id=?", (title_id,)).fetchone()

    graph = build_graph(conn)
    exclude = set()
    for r in conn.execute("SELECT title_id FROM library WHERE status='completed'").fetchall():
        exclude.add(r["title_id"])
    exclude.add(title_id)

    rec_ids = bfs_recommendations(title_id, graph, exclude, max_results=8)
    recommendations = []
    if rec_ids:
        placeholders = ",".join("?" * len(rec_ids))
        recommendations = conn.execute(
            f"SELECT * FROM titles WHERE id IN ({placeholders})", rec_ids
        ).fetchall()
        id_order = {id_: i for i, id_ in enumerate(rec_ids)}
        recommendations = sorted(recommendations, key=lambda x: id_order.get(x["id"], 999))

    conn.close()
    return render_template(
        "title.html",
        title=title,
        lib=lib,
        recommendations=recommendations,
    )


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    type_filter = request.args.get("type", "")
    conn = get_db()
    results = []
    if q:
        query = """
            SELECT * FROM titles
            WHERE (name LIKE ? OR genre LIKE ? OR description LIKE ?)
        """
        params = [f"%{q}%", f"%{q}%", f"%{q}%"]
        if type_filter in ("game", "movie", "series"):
            query += " AND type=?"
            params.append(type_filter)
        query += " ORDER BY rating DESC LIMIT 48"
        results = conn.execute(query, params).fetchall()
    conn.close()
    return render_template("search.html", results=results, q=q, type_filter=type_filter)


@app.route("/dsa")
def dsa():
    return render_template("dsa.html")


# --------------------------- API ---------------------------

@app.route("/api/library/add", methods=["POST"])
def api_add_library():
    data = request.get_json() or {}
    title_id = data.get("title_id")
    status = data.get("status", "want_to")
    priority = int(data.get("priority", 5))
    if status not in ("want_to", "currently", "completed"):
        status = "want_to"
    priority = max(1, min(10, priority))

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO library (title_id, status, priority, added_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(title_id) DO UPDATE SET
                status=excluded.status,
                priority=excluded.priority
            """,
            (title_id, status, priority, datetime.now().isoformat()),
        )
        conn.commit()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    finally:
        conn.close()


@app.route("/api/library/update", methods=["POST"])
def api_update_library():
    data = request.get_json() or {}
    title_id = data.get("title_id")
    status = data.get("status")
    priority = data.get("priority")

    conn = get_db()
    try:
        if status is not None:
            if status not in ("want_to", "currently", "completed"):
                return jsonify({"ok": False, "error": "bad status"}), 400
            conn.execute("UPDATE library SET status=? WHERE title_id=?", (status, title_id))
        if priority is not None:
            priority = max(1, min(10, int(priority)))
            conn.execute("UPDATE library SET priority=? WHERE title_id=?", (priority, title_id))
        conn.commit()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    finally:
        conn.close()


@app.route("/api/library/remove", methods=["POST"])
def api_remove_library():
    data = request.get_json() or {}
    title_id = data.get("title_id")
    conn = get_db()
    try:
        conn.execute("DELETE FROM library WHERE title_id=?", (title_id,))
        conn.commit()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    finally:
        conn.close()


@app.route("/api/next")
def api_next():
    conn = get_db()
    item = get_next_priority(conn)
    conn.close()
    if not item:
        return jsonify({"ok": False, "item": None})
    return jsonify({"ok": True, "item": item})


@app.route("/api/recommend/<int:title_id>")
def api_recommend(title_id):
    conn = get_db()
    graph = build_graph(conn)
    exclude = set()
    for r in conn.execute("SELECT title_id FROM library WHERE status='completed'").fetchall():
        exclude.add(r["title_id"])
    exclude.add(title_id)
    rec_ids = bfs_recommendations(title_id, graph, exclude, max_results=8)
    recs = []
    if rec_ids:
        placeholders = ",".join("?" * len(rec_ids))
        rows = conn.execute(
            f"SELECT id, name, type, genre, year, rating, image_url FROM titles WHERE id IN ({placeholders})",
            rec_ids,
        ).fetchall()
        id_order = {id_: i for i, id_ in enumerate(rec_ids)}
        rows = sorted(rows, key=lambda x: id_order.get(x["id"], 999))
        recs = [dict(r) for r in rows]
    conn.close()
    return jsonify({"ok": True, "recommendations": recs})


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json() or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"ok": False, "reply": "Say something about what you feel like playing or watching."})
    conn = get_db()
    try:
        reply = chat_recommend(message, conn)
        return jsonify({"ok": True, "reply": reply})
    finally:
        conn.close()


@app.route("/api/stats")
def api_stats():
    conn = get_db()
    stats = {
        "total": conn.execute("SELECT COUNT(*) FROM titles").fetchone()[0],
        "games": conn.execute("SELECT COUNT(*) FROM titles WHERE type='game'").fetchone()[0],
        "movies": conn.execute("SELECT COUNT(*) FROM titles WHERE type='movie'").fetchone()[0],
        "series": conn.execute("SELECT COUNT(*) FROM titles WHERE type='series'").fetchone()[0],
        "relations": conn.execute("SELECT COUNT(*) FROM relations").fetchone()[0],
        "library": conn.execute("SELECT COUNT(*) FROM library").fetchone()[0],
    }
    conn.close()
    return jsonify(stats)


# --------------------------- Main ---------------------------

if __name__ == "__main__":
    init_db(force_reseed=False)
    ensure_local_posters()
    print("PixelVerse ready – open http://127.0.0.1:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)
